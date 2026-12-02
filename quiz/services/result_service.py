from django.utils import timezone

from main.models import LessonProgress, Result
from quiz.models import StudentAnswer


class ResultService:

    SECOND_ATTEMPT_SCORE_MULTIPLIER = 0.8

    @staticmethod
    def finish(attempt):

        answers = StudentAnswer.objects.filter(
            attempt=attempt
        ).select_related(
            "question",
            "selected_option",
        ).prefetch_related(
            "selected_options__option",
            "question__options",
        )

        correct = 0
        wrong = 0
        unanswered = 0
        score = 0
        score_multiplier = (
            ResultService.SECOND_ATTEMPT_SCORE_MULTIPLIER
            if attempt.attempt_number == 2
            else 1
        )

        total_questions = attempt.quiz.questions.filter(
            is_active=True
        ).count()

        for answer in answers:

            question = answer.question

            result = False

            # ---------------------------------
            # Single Choice
            # ---------------------------------

            if question.question_type in [
                "single",
                "true_false",
            ]:

                if answer.selected_option:

                    result = answer.selected_option.is_correct

            # ---------------------------------
            # Multiple Choice
            # ---------------------------------

            elif question.question_type == "multiple":

                correct_ids = set(

                    question.options.filter(
                        is_correct=True
                    ).values_list(
                        "id",
                        flat=True
                    )

                )

                selected_ids = set(

                    answer.selected_options.values_list(
                        "option_id",
                        flat=True
                    )

                )

                result = (
                    correct_ids == selected_ids
                )

            # ---------------------------------
            # Short Text
            # ---------------------------------

            elif question.question_type == "short_text":

                expected = (
                    question.expected_answer
                    .strip()
                    .lower()
                )

                actual = (
                    answer.text_answer
                    .strip()
                    .lower()
                )

                result = (
                    expected == actual
                )

            # ---------------------------------
            # Essay
            # ---------------------------------

            elif question.question_type == "essay":

                result = False

            # ---------------------------------
            # Code
            # ---------------------------------

            elif question.question_type == "code":

                result = False

            answer.is_correct = result

            answer.score = (
                round(question.points * score_multiplier, 2)
                if result
                else 0
            )

            answer.save()

            if result:

                correct += 1

                score += answer.score

            else:

                has_answer = (

                    answer.selected_option

                    or answer.selected_options.exists()

                    or answer.text_answer.strip()

                    or answer.code_answer.strip()

                )

                if has_answer:

                    wrong += 1

                else:

                    unanswered += 1

        unanswered = max(total_questions - correct - wrong, 0)
        score = round(score, 2)

        max_score = sum(

            q.points

            for q in attempt.quiz.questions.filter(
                is_active=True
            )

        )

        percentage = 0

        if max_score:

            percentage = round(

                score * 100 / max_score,

                2

            )

        attempt.score = score

        attempt.percentage = percentage

        attempt.is_passed = (

            percentage >= attempt.quiz.passing_score

        )

        attempt.status = "submitted"
        if attempt.finished_at is None:
            attempt.finished_at = timezone.now()

        attempt.save()

        # Sync lesson progress and legacy Result so dashboard & course views reflect quiz completion
        lesson = attempt.quiz.lesson
        if lesson:
            progress_obj, _ = LessonProgress.objects.get_or_create(
                user=attempt.user,
                lesson=lesson,
            )
            if attempt.is_passed:
                progress_obj.completed = True
            progress_obj.score = max(progress_obj.score, int(round(percentage)))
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
            elif int(round(percentage)) > existing_result.percentage:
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