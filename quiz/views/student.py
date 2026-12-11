from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.urls import reverse
from django.utils import timezone
from main.permissions import can_access_course
from main.services.lesson_progression import can_access_lesson_by_progress
from main.services.lesson_guide import (
    has_completed_lesson_guides,
    requires_guide_completion,
)

from quiz.models import (
    Quiz,
    QuizAttempt,
    Question,
)

from quiz.services.answer_service import AnswerService
from quiz.services.result_service import ResultService


def _attempt_remaining_seconds(attempt):
    elapsed = (timezone.now() - attempt.started_at).total_seconds()
    return max(0, attempt.quiz.time_limit * 60 - int(elapsed))


def _guide_completion_redirect(request, lesson):
    if not can_access_course(request.user, lesson.course):
        messages.warning(
            request,
            "Kurs darslariga kirish uchun administrator so‘rovingizni "
            "tasdiqlashi kerak.",
        )
        return redirect("course_detail", course_id=lesson.course_id)
    if not can_access_lesson_by_progress(request.user, lesson):
        messages.warning(
            request,
            "Oldingi darsni o‘zlashtirmasdan bu testni bajarib bo‘lmaydi.",
        )
        return redirect("course_detail", course_id=lesson.course_id)
    if (
        requires_guide_completion(request.user, lesson)
        and not has_completed_lesson_guides(request.user, lesson)
    ):
        messages.warning(
            request,
            "Testni ishlashdan oldin PDF qo‘llanmaning barcha sahifalarini o‘qing.",
        )
        return redirect("lesson_detail", lesson_id=lesson.id)
    return None


# ==========================================================
# QUIZ START
# ==========================================================

@login_required
@transaction.atomic
def quiz_start(request, quiz_id):

    quiz = get_object_or_404(

        Quiz.objects.select_for_update(),

        pk=quiz_id,

        is_active=True,

    )

    blocked_response = _guide_completion_redirect(request, quiz.lesson)
    if blocked_response:
        return blocked_response

    # --------------------------------------------------
    # Continue active attempt
    # --------------------------------------------------

    active_attempt = (

        QuizAttempt.objects.filter(

            user=request.user,

            quiz=quiz,

            status="started",

        )

        .order_by("-started_at")

        .first()

    )

    if active_attempt:

        return redirect(

            "quiz:quiz_play",

            active_attempt.id,

        )

    attempt_count = QuizAttempt.objects.filter(
        user=request.user,
        quiz=quiz,
    ).count()

    if attempt_count >= QuizAttempt.MAX_ATTEMPTS:
        messages.warning(
            request,
            "Bu test uchun ikki urinishdan ham foydalandingiz.",
        )
        return redirect("lesson_detail", lesson_id=quiz.lesson_id)

    # --------------------------------------------------
    # Next attempt number
    # --------------------------------------------------

    attempt_number = attempt_count + 1

    # --------------------------------------------------
    # Create Attempt
    # --------------------------------------------------

    attempt = QuizAttempt.objects.create(

        user=request.user,

        quiz=quiz,

        attempt_number=attempt_number,

        status="started",

        remaining_seconds=quiz.time_limit * 60,

    )

    return redirect(

        "quiz:quiz_play",

        attempt.id,

    )


# ==========================================================
# QUIZ PLAY
# ==========================================================

@login_required
@transaction.atomic
def quiz_play(request, attempt_id):

    attempt = get_object_or_404(

        QuizAttempt,

        pk=attempt_id,

        user=request.user,

    )

    # Already Finished

    if attempt.status != "started":

        return redirect(

            "quiz:quiz_finish",

            attempt.id,

        )

    quiz = attempt.quiz

    blocked_response = _guide_completion_redirect(request, quiz.lesson)
    if blocked_response:
        return blocked_response

    questions = (

        quiz.questions

        .filter(is_active=True)

        .prefetch_related("options")

        .order_by("order")

    )

    if not questions.exists():

        return redirect(

            "quiz:quiz_finish",

            attempt.id,

        )

    remaining_seconds = _attempt_remaining_seconds(attempt)

    total = questions.count()

    try:

        current = int(
            request.GET.get("q", 1)
        )

    except ValueError:

        current = 1

    current = max(

        1,

        min(current, total)

    )

    question = questions[current - 1]

    student_answer = (
        attempt.answers
        .select_related(
            "selected_option"
        )
        .prefetch_related(
            "selected_options__option"
        )
        .filter(
            question=question
        )
        .first()
    )

    # ==========================================================
    # POST REQUEST
    # ==========================================================

    if request.method == "POST":

        # ------------------------------------------
        # Get Selected Answer
        # ------------------------------------------

        if question.question_type == "multiple":

            selected_option = request.POST.getlist(
                "selected_option"
            )

        else:

            selected_option = request.POST.get(
                "selected_option"
            )

        text_answer = request.POST.get(
            "text_answer",
            ""
        )

        code_answer = request.POST.get(
            "code_answer",
            ""
        )

        # ------------------------------------------
        # Save Answer
        # ------------------------------------------

        AnswerService.save_answer(

            attempt=attempt,

            question=question,

            selected_option_id=selected_option,

            text_answer=text_answer,

            code_answer=code_answer,

        )

        remaining_seconds = _attempt_remaining_seconds(attempt)
        attempt.remaining_seconds = remaining_seconds
        attempt.save(update_fields=["remaining_seconds"])

        if remaining_seconds <= 0:
            ResultService.finish(attempt)
            return redirect("quiz:quiz_finish", attempt.id)

        # ------------------------------------------
        # Navigation
        # ------------------------------------------

        action = request.POST.get(
            "action"
        )

        if action == "previous":

            previous_question = max(
                current - 1,
                1
            )

            return redirect(

                f"{reverse('quiz:quiz_play', args=[attempt.id])}?q={previous_question}"

            )

        elif action == "next":

            next_question = min(
                current + 1,
                total
            )

            return redirect(

                f"{reverse('quiz:quiz_play', args=[attempt.id])}?q={next_question}"

            )

        elif action == "finish":

            return redirect(

                "quiz:quiz_finish",

                attempt.id,

            )

    else:
        if remaining_seconds <= 0:
            attempt.remaining_seconds = 0
            attempt.save(update_fields=["remaining_seconds"])
            ResultService.finish(attempt)
            return redirect("quiz:quiz_finish", attempt.id)

        attempt.remaining_seconds = remaining_seconds
        attempt.save(update_fields=["remaining_seconds"])

    # ==========================================================
    # Progress
    # ==========================================================

    progress = int(
        (current / total) * 100
    )

    answered_count = attempt.answers.count()

    remaining_count = max(
        total - answered_count,
        0
    )

    # ==========================================================
    # Context
    # ==========================================================

    context = {

        "attempt": attempt,

        "quiz": quiz,

        "question": question,

        "student_answer": student_answer,

        "questions": questions,

        "current": current,

        "total": total,

        "progress": progress,

        "answered_count": answered_count,

        "remaining_count": remaining_count,

    }

    # ==========================================================
    # Render
    # ==========================================================

    return render(

        request,

        "quiz/engine.html",

        context,

    )


# ==========================================================
# QUIZ FINISH
# ==========================================================

@login_required
@transaction.atomic
def quiz_finish(request, attempt_id):

    attempt = get_object_or_404(
        QuizAttempt,
        pk=attempt_id,
        user=request.user,
    )

    blocked_response = _guide_completion_redirect(
        request,
        attempt.quiz.lesson,
    )
    if blocked_response:
        return blocked_response

    # Agar hali tugallanmagan bo'lsa
    if attempt.status != "submitted":

        attempt.finished_at = timezone.now()

        attempt.save(
            update_fields=[
                "finished_at"
            ]
        )

    result = ResultService.finish(attempt)

    context = {
        **result,
        "attempt": attempt,
        "quiz": attempt.quiz,
        "lesson": attempt.quiz.lesson,
        "can_retry": QuizAttempt.objects.filter(
            user=request.user,
            quiz=attempt.quiz,
        ).count() < QuizAttempt.MAX_ATTEMPTS,
    }

    return render(
        request,
        "quiz/result.html",
        context,
    )





# ==========================================================
# QUIZ REVIEW
# ==========================================================

@login_required
def quiz_review(request, attempt_id):

    attempt = get_object_or_404(

        QuizAttempt,

        pk=attempt_id,

        user=request.user,

    )

    blocked_response = _guide_completion_redirect(
        request,
        attempt.quiz.lesson,
    )
    if blocked_response:
        return blocked_response

    answers = (

        attempt.answers

        .select_related(

            "question",

            "selected_option",

        )

        .prefetch_related(

            "selected_options__option",

            "question__options",

        )

        .order_by(

            "question__order"

        )

    )

    total_score = sum(
        answer.score
        for answer in answers
    )

    total_points = sum(
        answer.question.points
        for answer in answers
    )

    context = {

        "attempt": attempt,

        "quiz": attempt.quiz,

        "answers": answers,

        "total_score": total_score,

        "total_points": total_points,

        "percentage": attempt.percentage,

        "is_passed": attempt.is_passed,
        "can_retry": QuizAttempt.objects.filter(
            user=request.user,
            quiz=attempt.quiz,
        ).count() < QuizAttempt.MAX_ATTEMPTS,
    }

    return render(

        request,

        "quiz/review.html",

        context,

    )




# ==========================================================
# SAVE ANSWER API (AJAX AUTOSAVE)
# ==========================================================

@login_required
@transaction.atomic
def save_answer_api(request):

    if request.method != "POST":

        return JsonResponse(

            {

                "success": False,

                "message": "POST request required.",

            },

            status=400,

        )

    attempt = get_object_or_404(

        QuizAttempt,

        pk=request.POST.get("attempt"),

        user=request.user,
    )

    if not can_access_course(request.user, attempt.quiz.lesson.course):
        return JsonResponse(
            {
                "success": False,
                "message": "Course enrollment is not approved.",
            },
            status=403,
        )

    if (
        requires_guide_completion(request.user, attempt.quiz.lesson)
        and not has_completed_lesson_guides(
            request.user,
            attempt.quiz.lesson,
        )
    ):
        return JsonResponse(
            {
                "success": False,
                "message": "PDF qo‘llanmaning barcha sahifalarini o‘qing.",
            },
            status=403,
        )

    # ------------------------------------
    # Quiz already finished
    # ------------------------------------

    if attempt.status != "started":

        return JsonResponse(

            {

                "success": False,

                "message": "Quiz already finished.",

            },

            status=400,

        )

    question = get_object_or_404(

        Question,

        pk=request.POST.get("question"),

        quiz=attempt.quiz,

    )

    if _attempt_remaining_seconds(attempt) <= 0:
        ResultService.finish(attempt)
        return JsonResponse(
            {
                "success": False,
                "message": "Quiz vaqti tugadi.",
            },
            status=400,
        )

    # ------------------------------------
    # Selected Option(s)
    # ------------------------------------

    if question.question_type == "multiple":

        selected_option = request.POST.getlist(

            "selected_option"

        )

    else:

        selected_option = request.POST.get(

            "selected_option"

        )

    # ------------------------------------
    # Save Answer
    # ------------------------------------

    AnswerService.save_answer(

        attempt=attempt,

        question=question,

        selected_option_id=selected_option,

        text_answer=request.POST.get(

            "text_answer",

            "",

        ),

        code_answer=request.POST.get(

            "code_answer",

            "",

        ),

    )

    answered = attempt.answers.count()

    total = attempt.quiz.questions.filter(
        is_active=True
    ).count()



    return JsonResponse(

        {

            "success": True,

            "message": "Saved",

            "total": total,

        }

    )