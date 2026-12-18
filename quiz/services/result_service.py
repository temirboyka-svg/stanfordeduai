from django.utils import timezone

from main.services.lesson_progression import MIN_QUIZ_UNLOCK_PERCENTAGE
from main.models import LessonProgress, Result
from quiz.models import QuizAttempt, StudentAnswer


class ResultService:

    @staticmethod
    def get_attempt_answers(attempt):
        active_questions = attempt.quiz.questions.filter(
            is_active=True,
        )
        answers = StudentAnswer.objects.filter(
            attempt=attempt,
            question__in=active_questions,
        ).select_related(
            "question",
            "selected_option",
        ).prefetch_related(
            "selected_options__option",
            "question__options",
        ).order_by(
            "question__order",
            "question_id",
            "-answered_at",
            "-pk",
        )

        latest_answers = {}
        for answer in answers:
            # Retain only the newest row for legacy duplicate answers.
            latest_answers.setdefault(answer.question_id, answer)
        return list(latest_answers.values())

    @staticmethod
    def finish(attempt):
        if attempt.status == "submitted":
            answers = ResultService.get_attempt_answers(attempt)
            total = attempt.quiz.questions.filter(is_active=True).count()
            correct = sum(answer.is_correct for answer in answers)
            wrong = sum(
                not answer.is_correct and bool(
                    answer.selected_option_id
                    or answer.selected_options.exists()
                    or answer.text_answer.strip()
                    or answer.code_answer.strip()
                )
                for answer in answers
            )
            return {
                "attempt": attempt,
                "correct": correct,
                "wrong": wrong,
                "unanswered": max(total - correct - wrong, 0),
                "total": total,
            }

        questions = list(
            attempt.quiz.questions.filter(
                is_active=True,
            ).order_by(
                "order",
                "pk",
            ).prefetch_related("options")
        )
        answers_by_question = {
            answer.question_id: answer
            for answer in ResultService.get_attempt_answers(attempt)
        }

        correct = 0
        wrong = 0
        unanswered = 0
        score = 0
        penalty_percent = min(max(attempt.attempt_number - 1, 0) * 10, 100)
        score_multiplier = (100 - penalty_percent) / 100

        total_questions = len(questions)

        for question in questions:
            answer = answers_by_question.get(question.pk)
            if answer is None:
                unanswered += 1
                continue

            result = False

            if question.question_type in [
                "single",
                "true_false",
            ]:
                if (
                    answer.selected_option
                    and answer.selected_option.question_id == question.pk
                ):
                    result = answer.selected_option.is_correct

            elif question.question_type == "multiple":
                correct_ids = {
                    option.pk
                    for option in question.options.all()
                    if option.is_correct
                }
                selected_ids = set(
                    answer.selected_options.values_list(
                        "option_id",
                        flat=True,
                    )
                )
                result = bool(correct_ids) and correct_ids == selected_ids

            elif question.question_type == "short_text":
                result = (
                    question.expected_answer.strip().lower()
                    == answer.text_answer.strip().lower()
                )

            answer.is_correct = result
            answer.score = (
                round(question.points * score_multiplier, 2)
                if result
                else 0
            )
            answer.save(update_fields=["is_correct", "score"])

            if result:
                correct += 1
                score += answer.score
            else:
                has_answer = bool(
                    answer.selected_option_id
                    or answer.selected_options.exists()
                    or answer.text_answer.strip()
                    or answer.code_answer.strip()
                )
                if has_answer:
                    wrong += 1
                else:
                    unanswered += 1

        score = round(score, 2)
        max_score = sum(question.points for question in questions)
        percentage = (
            min(100, max(0, round(score * 100 / max_score, 2)))
            if max_score
            else 0
        )

        attempt.score = score
        attempt.percentage = percentage
        attempt.penalty_percent = penalty_percent
        attempt.is_passed = percentage >= attempt.quiz.passing_score
        attempt.status = "submitted"
        if attempt.finished_at is None:
            attempt.finished_at = timezone.now()
        attempt.save()

        lesson = attempt.quiz.lesson
        if lesson:
            progress_obj, _ = LessonProgress.objects.get_or_create(
                user=attempt.user,
                lesson=lesson,
            )

            lesson_attempts = list(
                QuizAttempt.objects.filter(
                    user=attempt.user,
                    quiz__lesson=lesson,
                    quiz__is_active=True,
                    status="submitted",
                    percentage__gte=0,
                    percentage__lte=100,
                ).select_related("quiz")
            )
            progress_obj.completed = any(
                quiz_attempt.percentage >= max(
                    MIN_QUIZ_UNLOCK_PERCENTAGE,
                    quiz_attempt.quiz.passing_score,
                )
                for quiz_attempt in lesson_attempts
            )
            progress_obj.score = max(
                (
                    int(round(quiz_attempt.percentage))
                    for quiz_attempt in lesson_attempts
                ),
                default=0,
            )
            progress_obj.save()

            existing_result = Result.objects.filter(
                user=attempt.user,
                lesson=lesson,
            ).first()
            if existing_result is None:
                Result.objects.create(
                    user=attempt.user,
                    lesson=lesson,
                    score=int(round(score)),
                    total_questions=total_questions,
                    percentage=int(round(percentage)),
                )
            elif (
                existing_result.percentage < 0
                or existing_result.percentage > 100
                or int(round(percentage)) > existing_result.percentage
            ):
                existing_result.score = int(round(score))
                existing_result.total_questions = total_questions
                existing_result.percentage = int(round(percentage))
                existing_result.save()

        return {

            "attempt": attempt,

            "correct": correct,

            "wrong": wrong,

            "unanswered": unanswered,

            "total": total_questions,

        }