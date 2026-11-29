import json
import logging

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from main.permissions import is_admin, is_teacher
from quiz.models import Question, Quiz
from quiz.services.ai_question_generator import (
    AIQuestionConfigurationError,
    AIQuestionGenerationError,
    generate_quiz_question,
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
    if not isinstance(topic, str) or len(topic) > 500:
        return JsonResponse(
            {
                "success": False,
                "error": "Mavzu yoki ko‘rsatma 500 belgidan oshmasligi kerak.",
            },
            status=400,
        )

    try:
        question = generate_quiz_question(
            quiz=quiz,
            question_type=question_type,
            difficulty=difficulty,
            topic=topic.strip(),
        )
    except AIQuestionConfigurationError:
        return JsonResponse(
            {
                "success": False,
                "error": "AI sozlanmagan. OPENROUTER_API_KEY ni tekshiring.",
            },
            status=503,
        )
    except AIQuestionGenerationError:
        logger.exception("AI quiz question generation failed for quiz %s", quiz.id)
        return JsonResponse(
            {
                "success": False,
                "error": "AI savol yarata olmadi. Birozdan so‘ng qayta urinib ko‘ring.",
            },
            status=502,
        )

    return JsonResponse({"success": True, "question": question})
