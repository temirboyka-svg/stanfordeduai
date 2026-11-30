import json
import logging

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from main.permissions import is_admin, is_teacher
from quiz.models import AnswerOption, Question, Quiz
from quiz.services.ai_question_generator import (
    AIQuestionConfigurationError,
    AIQuestionGenerationError,
    generate_quiz_questions,
)


logger = logging.getLogger(__name__)


@login_required
@require_POST
def generate_ai_question(request, quiz_id):
    quiz = get_object_or_404(
        Quiz.objects.select_related("lesson", "lesson__course"),
        pk=quiz_id,
    )
    is_quiz_manager = (
        request.user.is_superuser
        or is_admin(request.user)
        or (
            is_teacher(request.user)
            and quiz.lesson.course.teacher_id == request.user.id
        )
    )
    if not is_quiz_manager:
        return JsonResponse(
            {"success": False, "error": "Bu quiz uchun ruxsatingiz yo‘q."},
            status=403,
        )

    try:
        request_data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"success": False, "error": "So‘rov ma’lumotlari noto‘g‘ri."},
            status=400,
        )
    if not isinstance(request_data, dict):
        return JsonResponse(
            {"success": False, "error": "So‘rov ma’lumotlari noto‘g‘ri."},
            status=400,
        )

    question_type = request_data.get("question_type")
    difficulty = request_data.get("difficulty")
    topic = request_data.get("topic", "")
    count = request_data.get("count", 1)
    valid_types = {value for value, _ in Question.QUESTION_TYPES}
    valid_difficulties = {
        value for value, _ in Question.DIFFICULTY_CHOICES
    }

    if not isinstance(question_type, str) or question_type not in valid_types:
        return JsonResponse(
            {"success": False, "error": "Savol turini tanlang."},
            status=400,
        )
    if not isinstance(difficulty, str) or difficulty not in valid_difficulties:
        return JsonResponse(
            {"success": False, "error": "Qiyinlik darajasini tanlang."},
            status=400,
        )
    if type(count) is not int or not 1 <= count <= 10:
        return JsonResponse(
            {
                "success": False,
                "error": "Bir martada 1 tadan 10 tagacha savol yaratish mumkin.",
            },
            status=400,
        )
    if not isinstance(topic, str) or len(topic) > 500:
        return JsonResponse(
            {
                "success": False,
                "error": "Mavzu yoki ko‘rsatma 500 belgidan oshmasligi kerak.",
            },
            status=400,
        )

    try:
        questions = generate_quiz_questions(
            quiz=quiz,
            question_type=question_type,
            difficulty=difficulty,
            topic=topic.strip(),
            count=count,
        )
    except AIQuestionConfigurationError:
        return JsonResponse(
            {
                "success": False,
                "error": (
                    "AI API kaliti sozlanmagan. GROQ_API_KEY yoki "
                    "OPENROUTER_API_KEY ni tekshiring."
                ),
            },
            status=503,
        )
    except AIQuestionGenerationError as exc:
        logger.exception("AI quiz question generation failed for quiz %s", quiz.id)
        return JsonResponse(
            {
                "success": False,
                "error": str(exc),
            },
            status=502,
        )

    if count == 1:
        return JsonResponse({"success": True, "question": questions[0]})

    last_question = (
        Question.objects.filter(quiz=quiz).order_by("-order", "-id").first()
    )
    next_order = last_question.order + 1 if last_question else 1
    with transaction.atomic():
        for index, generated in enumerate(questions):
            question = Question.objects.create(
                quiz=quiz,
                title=generated["title"],
                explanation=generated["explanation"],
                question_type=question_type,
                difficulty=difficulty,
                expected_answer=generated["expected_answer"],
                code=generated["code"],
                expected_code=generated["expected_code"],
                order=next_order + index,
            )
            AnswerOption.objects.bulk_create([
                AnswerOption(
                    question=question,
                    text=option["text"],
                    is_correct=option["is_correct"],
                    order=option_index,
                )
                for option_index, option in enumerate(
                    generated["options"], start=1
                )
            ])

    return JsonResponse({"success": True, "saved_count": len(questions)})
