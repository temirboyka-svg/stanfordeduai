import json
import logging
from uuid import uuid4

from .common import *
from django.contrib import messages
from django.core.files.storage import default_storage
from django.db import DatabaseError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from PIL import Image, UnidentifiedImageError
from main.video_utils import (
    has_completed_lesson_video,
    requires_video_completion,
)
from main.permissions import (
    can_access_course,
    superuser_required,
    mentor_or_superuser_required,
    teacher_or_superuser_required,
    owns_course_or_superuser,
    is_admin,
    is_teacher,
)
from main.telegram_utils import send_telegram_message_to_user
from main.services.ai_assignment_grader import (
    AIAssignmentGradingError,
    AIAssignmentInputError,
    grade_assignment_submission,
)
from main.services.ai_assignment_generator import (
    AIAssignmentGenerationError,
    generate_assignment,
)
from main.services.lesson_progression import can_access_lesson_by_progress
from main.services.deadline_service import (
    parse_assignment_datetime,
    recompute_assignment_deadline_penalty,
    student_matches_assignment,
)
from main.services.assignment_editor import (
    AssignmentEditorError,
    build_assignment_editor_content,
    sanitize_assignment_html,
    split_assignment_editor_content,
)
from main.services.assignment_service import adjusted_assignment_score


logger = logging.getLogger(__name__)

ASSIGNMENT_IMAGE_MAX_BYTES = 5 * 1024 * 1024
ASSIGNMENT_IMAGE_MAX_PIXELS = 25_000_000
ASSIGNMENT_IMAGE_EXTENSIONS = {
    "PNG": "png",
    "JPEG": "jpg",
    "GIF": "gif",
    "WEBP": "webp",
    "BMP": "bmp",
}


def _validated_assignment_score(value):
    try:
        score = int(value)
    except (TypeError, ValueError):
        return None
    return score if 0 <= score <= 5 else None


def _video_completion_redirect(request, lesson):
    if not can_access_course(request.user, lesson.course):
        messages.warning(
            request,
            'Kurs darslariga kirish uchun administrator so‘rovingizni '
            'tasdiqlashi kerak.',
        )
        return redirect('course_detail', course_id=lesson.course_id)
    if not can_access_lesson_by_progress(request.user, lesson):
        messages.warning(
            request,
            "Oldingi darsni o‘zlashtirmasdan bu vazifani bajarib bo‘lmaydi.",
        )
        return redirect('course_detail', course_id=lesson.course_id)
    if (
        requires_video_completion(request.user, lesson)
        and not has_completed_lesson_video(request.user, lesson)
    ):
        messages.warning(
            request,
            "Vazifani ishlashdan oldin dars videosini oxirigacha ko‘ring.",
        )
        return redirect('lesson_detail', lesson_id=lesson.id)
    return None


@login_required
@require_POST
def assignment_image_upload(request):
    lesson_id = request.POST.get("lesson_id")
    if not (request.user.is_superuser or is_admin(request.user)):
        if not is_teacher(request.user) or not lesson_id:
            return JsonResponse(
                {"error": {"message": "Rasm yuklashga ruxsatingiz yo‘q."}},
                status=403,
            )
        try:
            lesson = Lesson.objects.select_related("course").get(pk=lesson_id)
        except (Lesson.DoesNotExist, ValueError, TypeError):
            return JsonResponse(
                {"error": {"message": "Dars topilmadi."}},
                status=400,
            )
        if not owns_course_or_superuser(request.user, lesson.course):
            return JsonResponse(
                {"error": {"message": "Bu dars uchun ruxsatingiz yo‘q."}},
                status=403,
            )

    upload = request.FILES.get("upload")
    if upload is None:
        return JsonResponse(
            {"error": {"message": "Yuklash uchun rasm tanlang."}},
            status=400,
        )
    if upload.size > ASSIGNMENT_IMAGE_MAX_BYTES:
        return JsonResponse(
            {"error": {"message": "Rasm hajmi 5 MB dan oshmasligi kerak."}},
            status=400,
        )

    try:
        with Image.open(upload) as image:
            image_format = image.format
            width, height = image.size
            if (
                image_format in ASSIGNMENT_IMAGE_EXTENSIONS
                and width * height <= ASSIGNMENT_IMAGE_MAX_PIXELS
            ):
                image.verify()
    except (
        Image.DecompressionBombError,
        OSError,
        UnidentifiedImageError,
    ):
        return JsonResponse(
            {"error": {"message": "Rasm fayli buzilgan yoki yaroqsiz."}},
            status=400,
        )

    if image_format not in ASSIGNMENT_IMAGE_EXTENSIONS:
        return JsonResponse(
            {
                "error": {
                    "message": (
                        "PNG, JPEG, GIF, WebP yoki BMP rasm yuklang."
                    )
                }
            },
            status=400,
        )
    if width * height > ASSIGNMENT_IMAGE_MAX_PIXELS:
        return JsonResponse(
            {"error": {"message": "Rasm o‘lchami juda katta."}},
            status=400,
        )

    upload.seek(0)
    file_name = default_storage.save(
        "assignment_images/{}.{}".format(
            uuid4().hex,
            ASSIGNMENT_IMAGE_EXTENSIONS[image_format],
        ),
        upload,
    )
    return JsonResponse({"url": default_storage.url(file_name)})


@login_required
@require_POST
def generate_ai_assignment(request):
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

    lesson_id = request_data.get("lesson_id")
    topic = request_data.get("topic")
    level_preference = request_data.get("level_preference")
    score = request_data.get("score")
    question_count = request_data.get("question_count")
    draft_title = request_data.get("draft_title", "")
    draft_description = request_data.get("draft_description", "")
    if type(lesson_id) is not int:
        return JsonResponse(
            {"success": False, "error": "Darsni tanlang."},
            status=400,
        )
    if not isinstance(topic, str) or not topic.strip() or len(topic) > 500:
        return JsonResponse(
            {
                "success": False,
                "error": "Mavzu yoki ko‘rsatma 1–500 belgi bo‘lishi kerak.",
            },
            status=400,
        )
    if (
        not isinstance(level_preference, str)
        or level_preference not in {"auto", "easy", "medium", "hard"}
    ):
        return JsonResponse(
            {"success": False, "error": "Qiyinlik darajasini tanlang."},
            status=400,
        )
    if type(score) is not int or not 1 <= score <= 5:
        return JsonResponse(
            {"success": False, "error": "Ball 1 dan 5 gacha bo‘lishi kerak."},
            status=400,
        )
    if type(question_count) is not int or not 1 <= question_count <= 10:
        return JsonResponse(
            {
                "success": False,
                "error": "Masalalar soni 1 dan 10 gacha bo‘lishi kerak.",
            },
            status=400,
        )
    if (
        not isinstance(draft_title, str)
        or len(draft_title) > 255
        or not isinstance(draft_description, str)
        or len(draft_description) > 10000
    ):
        return JsonResponse(
            {
                "success": False,
                "error": "Kiritilgan nom yoki tavsif hajmi me’yordan oshdi.",
            },
            status=400,
        )

    lesson = get_object_or_404(
        Lesson.objects.select_related("course"),
        pk=lesson_id,
    )
    can_manage_lesson = (
        request.user.is_superuser
        or is_admin(request.user)
        or (
            is_teacher(request.user)
            and lesson.course.teacher_id == request.user.id
        )
    )
    if not can_manage_lesson:
        return JsonResponse(
            {"success": False, "error": "Bu dars uchun ruxsatingiz yo‘q."},
            status=403,
        )

    try:
        assignment = generate_assignment(
            lesson=lesson,
            topic=topic.strip(),
            level_preference=level_preference,
            score=score,
            question_count=question_count,
            draft_title=draft_title.strip(),
            draft_description=draft_description.strip(),
        )
    except AIAssignmentGenerationError as exc:
        logger.warning(
            "AI assignment generation failed for lesson %s: %s",
            lesson.id,
            exc,
        )
        return JsonResponse(
            {"success": False, "error": str(exc)},
            status=502,
        )

    return JsonResponse({"success": True, "assignment": assignment})


@login_required
def add_assignment_submission(request, assignment_id):

    assignment = get_object_or_404(Assignment, id=assignment_id)
    if not (
        request.user.is_superuser
        or is_admin(request.user)
        or is_teacher(request.user)
    ):
        if not student_matches_assignment(request.user, assignment):
            messages.error(request, "Bu vazifa sizning sinfingizga belgilanmagan.")
            return redirect('student_assignments')
        if assignment.available_at and timezone.now() < assignment.available_at:
            messages.error(request, "Bu vazifa hali boshlanmagan.")
            return redirect('student_assignments')
    blocked_response = _video_completion_redirect(
        request,
        assignment.lesson,
    )
    if blocked_response:
        return blocked_response

    if request.method == "POST":
        message = (request.POST.get("message") or "").strip()
        attachment = request.FILES.get("attachment")
        if not message and not attachment:
            messages.error(request, "Javob matnini yoki faylni yuboring.")
            return redirect('lesson_detail', lesson_id=assignment.lesson.id)

        with transaction.atomic():
            locked_assignment = get_object_or_404(
                Assignment.objects.select_for_update(),
                id=assignment.id,
            )
            attempt_count = AssignmentSubmission.objects.filter(
                assignment=locked_assignment,
                student=request.user,
            ).count()
            if attempt_count >= 3:
                messages.error(
                    request,
                    "Bu masala uchun 3 ta urinishdan foydalanib bo‘ldingiz.",
                )
                return redirect('lesson_detail', lesson_id=assignment.lesson.id)

            submission = AssignmentService.submit_assignment(
                assignment=locked_assignment,
                student=request.user,
                message=message,
                attachment=attachment,
                attempt_number=attempt_count + 1,
            )

        recompute_assignment_deadline_penalty(
            request.user,
            assignment,
        )
        try:
            result = grade_assignment_submission(submission)
        except AIAssignmentInputError as exc:
            logger.info(
                "AI could not read submission %s: %s",
                submission.id,
                exc,
            )
            messages.warning(
                request,
                f"Vazifa qabul qilindi. {exc} O‘qituvchi tekshiradi.",
            )
        except AIAssignmentGradingError as exc:
            logger.warning(
                "AI grading unavailable for submission %s: %s",
                submission.id,
                exc,
            )
            messages.warning(
                request,
                f"Vazifa saqlandi, ammo {exc} O‘qituvchi tekshiradi.",
            )
        else:
            submission.ai_score = result["score"]
            submission.unadjusted_score = result["score"]
            submission.score = adjusted_assignment_score(
                result["score"],
                submission.attempt_number,
            )
            submission.ai_feedback = result["feedback"]
            submission.ai_resources = result["resources"]
            submission.ai_graded_at = timezone.now()
            submission.status = "checked"
            submission.save(update_fields=[
                "ai_score",
                "unadjusted_score",
                "score",
                "ai_feedback",
                "ai_resources",
                "ai_graded_at",
                "status",
            ])
            messages.success(
                request,
                "Vazifangiz AI tomonidan baholandi. Natija quyida ko‘rsatilgan.",
            )

    return redirect('lesson_detail', lesson_id=assignment.lesson.id)


@mentor_or_superuser_required
def add_assignment_reply(request, submission_id):

    submission = get_object_or_404(AssignmentSubmission, id=submission_id)

    if request.method == "POST":
        score = _validated_assignment_score(request.POST.get('score'))
        if score is None:
            messages.error(request, "Ball 0 dan 5 gacha bo‘lishi kerak.")
            return redirect(
                'lesson_detail',
                lesson_id=submission.assignment.lesson.id,
            )

        AssignmentReply.objects.create(
            submission=submission,
            mentor=request.user,
            message=request.POST.get('message', ''),
            score=adjusted_assignment_score(
                score,
                submission.attempt_number,
            )
        )

        submission.unadjusted_score = score
        submission.score = adjusted_assignment_score(
            score,
            submission.attempt_number,
        )
        submission.status = 'checked'
        submission.save(update_fields=[
            'unadjusted_score',
            'score',
            'status',
        ])

        profile, _ = UserProfile.objects.get_or_create(user=submission.student)
        if profile.telegram_chat_id:
            send_telegram_message_to_user(
                profile.telegram_chat_id,
                "✅ Vazifangiz tekshirildi!"
            )

    return redirect('lesson_detail', lesson_id=submission.assignment.lesson.id)


@superuser_required
def assignments_list(request):

    assignments = Assignment.objects.exclude(
        schedule__isnull=False,
        schedule__assignment_template__isnull=False,
    ).select_related(
        'lesson',
        'lesson__course'
    )

    return render(
        request,
        'admin_panel/assignments.html',
        {'assignments': assignments}
    )


@superuser_required
def assignment_add(request, lesson_id=None):
    lesson = None

    if lesson_id:
        lesson = get_object_or_404(Lesson, pk=lesson_id)

    lessons = Lesson.objects.all()
    if request.method == "POST":
        raw_editor_content = request.POST.get("combined_html", "")
        try:
            title, description = split_assignment_editor_content(
                raw_editor_content
            )
        except AssignmentEditorError as exc:
            return render(
                request,
                "admin_panel/assignment_add.html",
                {
                    "lesson": lesson,
                    "lessons": lessons,
                    "selected_lesson_id": (
                        lesson.id if lesson else request.POST.get("lesson")
                    ),
                    "editor_content": sanitize_assignment_html(
                        raw_editor_content
                    ),
                    "editor_error": str(exc),
                },
            )
        if lesson:
            selected_lesson = lesson
        else:
            lesson_pk = request.POST.get("lesson")
            selected_lesson = get_object_or_404(Lesson, pk=lesson_pk)
        available_at = parse_assignment_datetime(
            request.POST.get("available_at")
        )
        deadline = parse_assignment_datetime(
            request.POST.get("deadline")
        )
        if available_at and deadline and deadline <= available_at:
            return render(
                request,
                "admin_panel/assignment_add.html",
                {
                    "lesson": lesson,
                    "lessons": lessons,
                    "selected_lesson_id": selected_lesson.id,
                    "editor_content": sanitize_assignment_html(
                        raw_editor_content
                    ),
                    "editor_error": (
                        "Topshirish muddati boshlanish vaqtidan keyin "
                        "bo‘lishi kerak."
                    ),
                },
            )

        Assignment.objects.create(
            lesson=selected_lesson,
            title=title,
            description=description,
            assignment_type=request.POST.get("assignment_type"),
            score=request.POST.get("score") or 5,
            level=request.POST.get("level"),
            target_class_name=request.POST.get("target_class_name", "").strip(),
            available_at=available_at,
            deadline=deadline,
        )

        return redirect("admin_lesson_assignments", selected_lesson.id)

    return render(
        request,
        "admin_panel/assignment_add.html",
        {
            "lesson": lesson,
            "lessons": lessons,
            "selected_lesson_id": lesson.id if lesson else "",
            "editor_content": "",
        },
    )


@superuser_required
def assignment_edit(request, id):

    assignment = get_object_or_404(Assignment, id=id)
    lessons = Lesson.objects.all()
    editor_content = build_assignment_editor_content(
        assignment.title,
        assignment.description,
    )

    if request.method == 'POST':
        raw_editor_content = request.POST.get("combined_html", "")
        try:
            title, description = split_assignment_editor_content(
                raw_editor_content
            )
        except AssignmentEditorError as exc:
            return render(
                request,
                'admin_panel/assignment_edit.html',
                {
                    'assignment': assignment,
                    'lessons': lessons,
                    'editor_content': sanitize_assignment_html(
                        raw_editor_content
                    ),
                    'editor_error': str(exc),
                },
            )
        assignment.lesson_id = request.POST.get('lesson')
        assignment.title = title
        assignment.description = description
        assignment.score = request.POST.get('score') or 5
        assignment.level = request.POST.get('level')
        assignment.assignment_type = request.POST.get('assignment_type')
        available_at = parse_assignment_datetime(
            request.POST.get("available_at")
        )
        deadline = parse_assignment_datetime(
            request.POST.get("deadline")
        )
        if available_at and deadline and deadline <= available_at:
            return render(
                request,
                'admin_panel/assignment_edit.html',
                {
                    'assignment': assignment,
                    'lessons': lessons,
                    'editor_content': sanitize_assignment_html(
                        request.POST.get("combined_html", "")
                    ),
                    'editor_error': (
                        "Topshirish muddati boshlanish vaqtidan keyin "
                        "bo‘lishi kerak."
                    ),
                },
            )
        assignment.target_class_name = request.POST.get(
            "target_class_name",
            "",
        ).strip()
        assignment.available_at = available_at
        assignment.deadline = deadline
        assignment.save()

        return redirect('assignments_list')

    return render(
        request,
        'admin_panel/assignment_edit.html',
        {
            'assignment': assignment,
            'lessons': lessons,
            'editor_content': editor_content,
        }
    )


@superuser_required
def assignment_delete(request, id):
    assignment = get_object_or_404(Assignment, id=id)
    try:
        with transaction.atomic():
            assignment.delete()
    except ProtectedError:
        messages.error(request, 'Bu vazifani o‘chirib bo‘lmaydi: unga bog‘liq ma’lumotlar mavjud.')
        return redirect('assignments_list')
    except DatabaseError:
        logger.exception('Assignment delete failed for assignment %s', id)
        messages.error(request, 'Vazifani o‘chirishda ma’lumotlar bazasi xatosi yuz berdi.')
        return redirect('assignments_list')
    return redirect('assignments_list')


@login_required
def assignment_detail(request, assignment_id):

    assignment = get_object_or_404(Assignment, id=assignment_id)
    if not (
        request.user.is_superuser
        or is_admin(request.user)
        or is_teacher(request.user)
    ):
        if not student_matches_assignment(request.user, assignment):
            messages.error(request, "Bu vazifa sizning sinfingizga belgilanmagan.")
            return redirect('student_assignments')
        if (
            assignment.available_at
            and timezone.now() < assignment.available_at
        ):
            messages.error(request, "Bu vazifa hali boshlanmagan.")
            return redirect('student_assignments')
    blocked_response = _video_completion_redirect(
        request,
        assignment.lesson,
    )
    if blocked_response:
        return blocked_response

    return render(
        request,
        'student_panel/assignment_detail.html',
        {'assignment': assignment}
    )


@superuser_required
def admin_lesson_assignments(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    assignments = Assignment.objects.filter(lesson=lesson).exclude(
        schedule__isnull=False,
        schedule__assignment_template__isnull=False,
    )

    return render(
        request,
        "admin_panel/lesson_assignments.html",
        {"lesson": lesson, "assignments": assignments},
    )


@mentor_or_superuser_required
def mentor_assignments(request):

    submissions_qs = AssignmentSubmission.objects.select_related(
        'student',
        'assignment'
    )
    if not request.user.is_superuser:
        student_ids = MentorStudent.objects.filter(
            mentor=request.user
        ).values_list('student_id', flat=True)
        submissions_qs = submissions_qs.filter(student_id__in=student_ids)

    submissions = submissions_qs.order_by('-created_at')

    return render(
        request,
        'mentor_panel/assignments.html',
        {'submissions': submissions}
    )


@mentor_or_superuser_required
def mentor_assignment(request, id):

    submission = get_object_or_404(AssignmentSubmission, id=id)
    if not request.user.is_superuser:
        is_assigned = MentorStudent.objects.filter(
            mentor=request.user,
            student=submission.student
        ).exists()
        if not is_assigned:
            return redirect('mentor_assignments')

    if request.method == 'POST':
        score = _validated_assignment_score(request.POST.get('score'))
        if score is None:
            messages.error(request, "Ball 0 dan 5 gacha bo‘lishi kerak.")
            return redirect('mentor_assignment', submission.id)

        message = request.POST.get('message', '')

        adjusted_score = adjusted_assignment_score(
            score,
            submission.attempt_number,
        )
        submission.unadjusted_score = score
        submission.score = adjusted_score
        submission.status = 'checked'
        submission.save(update_fields=[
            'unadjusted_score',
            'score',
            'status',
        ])

        AssignmentReply.objects.create(
            submission=submission,
            mentor=request.user,
            message=message,
            score=adjusted_score
        )

        profile = UserProfile.objects.filter(user=submission.student).first()
        if profile and profile.telegram_chat_id:
            send_telegram_message_to_user(
                profile.telegram_chat_id,
                f"✅ Vazifangiz tekshirildi!\n⭐ Ball: {adjusted_score}"
            )

        return redirect('mentor_assignments')

    return render(
        request,
        'mentor_panel/mentor_assignment.html',
        {'submission': submission}
    )


@teacher_or_superuser_required
def teacher_lesson_assignments(request, id):

    lesson = get_object_or_404(Lesson, id=id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    assignments = Assignment.objects.filter(lesson=lesson).exclude(
        schedule__isnull=False,
        schedule__assignment_template__isnull=False,
    )

    return render(
        request,
        'teacher_panel/assignments.html',
        {'lesson': lesson, 'assignments': assignments}
    )


@teacher_or_superuser_required
def teacher_assignment_add(request, lesson_id):

    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    class_names = UserProfile.objects.filter(
        class_name__isnull=False,
    ).exclude(
        class_name='',
    ).values_list(
        'class_name',
        flat=True,
    ).distinct().order_by('class_name')

    if request.method == 'POST':
        raw_editor_content = request.POST.get("combined_html", "")
        try:
            title, description = split_assignment_editor_content(
                raw_editor_content
            )
        except AssignmentEditorError as exc:
            return render(
                request,
                'teacher_panel/assignment_add.html',
                {
                    'lesson': lesson,
                    'class_names': class_names,
                    'editor_content': sanitize_assignment_html(
                        raw_editor_content
                    ),
                    'editor_error': str(exc),
                },
            )
        available_at = parse_assignment_datetime(
            request.POST.get("available_at")
        )
        deadline = parse_assignment_datetime(
            request.POST.get("deadline")
        )
        if available_at and deadline and deadline <= available_at:
            return render(
                request,
                'teacher_panel/assignment_add.html',
                {
                    'lesson': lesson,
                    'class_names': class_names,
                    'editor_content': sanitize_assignment_html(
                        raw_editor_content
                    ),
                    'editor_error': (
                        "Topshirish muddati boshlanish vaqtidan keyin "
                        "bo‘lishi kerak."
                    ),
                },
            )
        Assignment.objects.create(
            lesson=lesson,
            title=title,
            description=description,
            assignment_type=request.POST.get('assignment_type'),
            score=request.POST.get('score') or 5,
            level=request.POST.get('level'),
            target_class_name=request.POST.get(
                "target_class_name",
                "",
            ).strip(),
            available_at=available_at,
            deadline=deadline,
        )

        return redirect('teacher_lesson_assignments', lesson.id)

    return render(
        request,
        'teacher_panel/assignment_add.html',
        {
            'lesson': lesson,
            'class_names': class_names,
            'editor_content': '',
        }
    )


@teacher_or_superuser_required
def teacher_assignment_edit(request, id):

    assignment = get_object_or_404(Assignment, id=id)
    if not owns_course_or_superuser(request.user, assignment.lesson.course):
        return redirect('/')

    class_names = UserProfile.objects.filter(
        class_name__isnull=False,
    ).exclude(
        class_name='',
    ).values_list(
        'class_name',
        flat=True,
    ).distinct().order_by('class_name')
    editor_content = build_assignment_editor_content(
        assignment.title,
        assignment.description,
    )

    if request.method == 'POST':
        raw_editor_content = request.POST.get("combined_html", "")
        try:
            title, description = split_assignment_editor_content(
                raw_editor_content
            )
        except AssignmentEditorError as exc:
            return render(
                request,
                'teacher_panel/assignment_edit.html',
                {
                    'assignment': assignment,
                    'class_names': class_names,
                    'editor_content': sanitize_assignment_html(
                        raw_editor_content
                    ),
                    'editor_error': str(exc),
                },
            )
        assignment.title = title
        assignment.description = description
        assignment.score = request.POST.get('score') or 5
        assignment.level = request.POST.get('level')
        assignment.assignment_type = request.POST.get('assignment_type')
        available_at = parse_assignment_datetime(
            request.POST.get("available_at")
        )
        deadline = parse_assignment_datetime(
            request.POST.get("deadline")
        )
        if available_at and deadline and deadline <= available_at:
            return render(
                request,
                'teacher_panel/assignment_edit.html',
                {
                    'assignment': assignment,
                    'class_names': class_names,
                    'editor_content': sanitize_assignment_html(
                        request.POST.get("combined_html", "")
                    ),
                    'editor_error': (
                        "Topshirish muddati boshlanish vaqtidan keyin "
                        "bo‘lishi kerak."
                    ),
                },
            )
        assignment.target_class_name = request.POST.get(
            "target_class_name",
            "",
        ).strip()
        assignment.available_at = available_at
        assignment.deadline = deadline
        assignment.save()

        return redirect('teacher_lesson_assignments', assignment.lesson.id)

    return render(
        request,
        'teacher_panel/assignment_edit.html',
        {
            'assignment': assignment,
            'class_names': class_names,
            'editor_content': editor_content,
        }
    )


@teacher_or_superuser_required
def teacher_assignment_delete(request, id):

    assignment = get_object_or_404(Assignment, id=id)
    if not owns_course_or_superuser(request.user, assignment.lesson.course):
        return redirect('/')
    lesson_id = assignment.lesson.id
    try:
        with transaction.atomic():
            assignment.delete()
    except ProtectedError:
        messages.error(request, 'Bu vazifani o‘chirib bo‘lmaydi: unga bog‘liq ma’lumotlar mavjud.')
        return redirect('teacher_lesson_assignments', lesson_id)
    except DatabaseError:
        logger.exception('Assignment delete failed for assignment %s', id)
        messages.error(request, 'Vazifani o‘chirishda ma’lumotlar bazasi xatosi yuz berdi.')
        return redirect('teacher_lesson_assignments', lesson_id)

    return redirect('teacher_lesson_assignments', lesson_id)


@teacher_or_superuser_required
def teacher_submissions(request):

    if request.user.is_superuser:
        submissions = AssignmentSubmission.objects.all()
    else:
        submissions = AssignmentSubmission.objects.filter(
            assignment__lesson__course__teacher=request.user
        )

    submissions = submissions.select_related(
        'student',
        'assignment',
        'assignment__lesson',
    )

    student_filter = request.GET.get('student', '').strip()
    assignment_filter = request.GET.get('assignment', '').strip()
    status_filter = request.GET.get('status', '').strip()
    score_filter = request.GET.get('score', '').strip()

    if student_filter:
        submissions = submissions.filter(
            Q(student__first_name__icontains=student_filter)
            | Q(student__last_name__icontains=student_filter)
            | Q(student__username__icontains=student_filter)
        )
    if assignment_filter:
        submissions = submissions.filter(assignment_id=assignment_filter)
    if status_filter:
        submissions = submissions.filter(status=status_filter)
    if score_filter:
        submissions = submissions.filter(score=score_filter)

    submissions = submissions.order_by('-created_at')

    if request.user.is_superuser:
        assignments = Assignment.objects.all()
    else:
        assignments = Assignment.objects.filter(
            lesson__course__teacher=request.user
        )

    return render(
        request,
        'teacher_panel/submissions.html',
        {
            'submissions': submissions,
            'assignments': assignments.order_by('title').distinct(),
            'status_choices': AssignmentSubmission.STATUS_CHOICES,
            'student_filter': student_filter,
            'assignment_filter': assignment_filter,
            'status_filter': status_filter,
            'score_filter': score_filter,
        }
    )


@teacher_or_superuser_required
def teacher_check_submission(request, id):

    submission = get_object_or_404(AssignmentSubmission, id=id)
    if not owns_course_or_superuser(request.user, submission.assignment.lesson.course):
        return redirect('/')

    if request.method == 'POST':
        score = _validated_assignment_score(request.POST.get('score'))
        if score is None:
            messages.error(request, "Ball 0 dan 5 gacha bo‘lishi kerak.")
            return redirect('teacher_check_submission', submission.id)
        submission.unadjusted_score = score
        submission.score = adjusted_assignment_score(
            score,
            submission.attempt_number,
        )
        submission.status = 'checked'
        submission.save(update_fields=[
            'unadjusted_score',
            'score',
            'status',
        ])

        return redirect('teacher_submissions')

    return render(
        request,
        'teacher_panel/check_submission.html',
        {'submission': submission}
    )


@teacher_or_superuser_required
@require_POST
def teacher_submission_delete(request, id):

    submission = get_object_or_404(AssignmentSubmission, id=id)
    if not owns_course_or_superuser(
        request.user,
        submission.assignment.lesson.course
    ):
        return redirect('/')

    submission.delete()
    messages.success(request, "Topshiriq o‘chirildi.")

    return redirect('teacher_submissions')


# MATERIAL

@superuser_required
def materials_list(request):

    materials = LessonMaterial.objects.select_related('lesson').order_by('-id')

    return render(
        request,
        'admin_panel/materials_list.html',
        {'materials': materials}
    )


@superuser_required
def material_add(request, lesson_id=None):
    lesson = None

    if lesson_id:
        lesson = get_object_or_404(Lesson, pk=lesson_id)

    if request.method == "POST":
        if lesson:
            selected_lesson = lesson
        else:
            lesson_pk = request.POST.get("lesson")
            selected_lesson = get_object_or_404(Lesson, pk=lesson_pk)

        LessonMaterial.objects.create(
            lesson=selected_lesson,
            title=request.POST.get("title"),
            file=request.FILES.get("file")
        )

        return redirect("admin_lesson_materials", selected_lesson.id)

    lessons = Lesson.objects.all()

    return render(
        request,
        "admin_panel/material_add.html",
        {"lesson": lesson, "lessons": lessons},
    )


@superuser_required
def material_edit(request, material_id):

    material = get_object_or_404(LessonMaterial, id=material_id)
    lessons = Lesson.objects.all()

    if request.method == 'POST':
        material.lesson = get_object_or_404(Lesson, id=request.POST.get('lesson'))
        material.title = request.POST.get('title')

        if request.FILES.get('file'):
            material.file = request.FILES.get('file')

        material.save()

        return redirect('materials_list')

    return render(
        request,
        'admin_panel/material_edit.html',
        {'material': material, 'lessons': lessons}
    )


@superuser_required
def material_delete(request, material_id):

    material = get_object_or_404(LessonMaterial, id=material_id)
    material.delete()

    return redirect('materials_list')


@superuser_required
def admin_lesson_materials(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    materials = LessonMaterial.objects.filter(lesson=lesson)

    return render(
        request,
        "admin_panel/lesson_materials.html",
        {"lesson": lesson, "materials": materials},
    )


@teacher_or_superuser_required
def teacher_materials(request, lesson_id):

    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    materials = LessonMaterial.objects.filter(lesson=lesson)

    return render(
        request,
        'teacher_panel/materials.html',
        {'lesson': lesson, 'materials': materials}
    )


@teacher_or_superuser_required
def teacher_material_add(request, lesson_id):

    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    if request.method == 'POST':
        LessonMaterial.objects.create(
            lesson=lesson,
            title=request.POST.get('title'),
            file=request.FILES.get('file')
        )

        return redirect('teacher_materials', lesson.id)

    return render(
        request,
        'teacher_panel/material_add.html',
        {'lesson': lesson}
    )


@teacher_or_superuser_required
def teacher_material_edit(request, material_id):

    material = get_object_or_404(LessonMaterial, id=material_id)
    if not owns_course_or_superuser(request.user, material.lesson.course):
        return redirect('/')

    if request.method == 'POST':
        material.title = request.POST.get('title')

        if request.FILES.get('file'):
            material.file = request.FILES.get('file')

        material.save()

        return redirect('teacher_materials', material.lesson.id)

    return render(
        request,
        'teacher_panel/material_edit.html',
        {'material': material}
    )


@teacher_or_superuser_required
def teacher_material_delete(request, material_id):

    material = get_object_or_404(LessonMaterial, id=material_id)
    if not owns_course_or_superuser(request.user, material.lesson.course):
        return redirect('/')

    lesson_id = material.lesson.id
    material.delete()

    return redirect('teacher_materials', lesson_id)
