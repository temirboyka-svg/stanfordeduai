import logging

from .common import *
from django.contrib import messages
from django.utils import timezone
from main.video_utils import (
    requires_video_completion,
    video_completion_session_key,
)
from main.permissions import (
    superuser_required,
    mentor_or_superuser_required,
    teacher_or_superuser_required,
    owns_course_or_superuser,
)
from main.telegram_utils import send_telegram_message_to_user
from main.services.ai_assignment_grader import (
    AIAssignmentGradingError,
    AIAssignmentInputError,
    grade_assignment_submission,
)


logger = logging.getLogger(__name__)


def _validated_assignment_score(value):
    try:
        score = int(value)
    except (TypeError, ValueError):
        return None
    return score if 0 <= score <= 5 else None


def _video_completion_redirect(request, lesson):
    if (
        requires_video_completion(request.user, lesson)
        and not request.session.get(video_completion_session_key(lesson.id), False)
    ):
        messages.warning(
            request,
            "Vazifani ishlashdan oldin dars videosini oxirigacha ko‘ring.",
        )
        return redirect('lesson_detail', lesson_id=lesson.id)
    return None


@login_required
def add_assignment_submission(request, assignment_id):

    assignment = get_object_or_404(Assignment, id=assignment_id)
    blocked_response = _video_completion_redirect(
        request,
        assignment.lesson,
    )
    if blocked_response:
        return blocked_response

    existing_submission = AssignmentSubmission.objects.filter(
        assignment=assignment,
        student=request.user
    ).exists()

    if existing_submission:
        return redirect('lesson_detail', lesson_id=assignment.lesson.id)

    if request.method == "POST":
        message = (request.POST.get("message") or "").strip()
        attachment = request.FILES.get("attachment")
        if not message and not attachment:
            messages.error(request, "Javob matnini yoki faylni yuboring.")
            return redirect('lesson_detail', lesson_id=assignment.lesson.id)

        submission = AssignmentService.submit_assignment(
            assignment=assignment,
            student=request.user,
            message=message,
            attachment=attachment,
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
            submission.score = result["score"]
            submission.ai_feedback = result["feedback"]
            submission.ai_resources = result["resources"]
            submission.ai_graded_at = timezone.now()
            submission.status = "checked"
            submission.save(update_fields=[
                "ai_score",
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
            score=score
        )

        submission.score = score
        submission.status = 'checked'
        submission.save()

        profile, _ = UserProfile.objects.get_or_create(user=submission.student)
        if profile.telegram_chat_id:
            send_telegram_message_to_user(
                profile.telegram_chat_id,
                "✅ Vazifangiz tekshirildi!"
            )

    return redirect('lesson_detail', lesson_id=submission.assignment.lesson.id)


@superuser_required
def assignments_list(request):

    assignments = Assignment.objects.select_related(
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

    if request.method == "POST":
        if lesson:
            selected_lesson = lesson
        else:
            lesson_pk = request.POST.get("lesson")
            selected_lesson = get_object_or_404(Lesson, pk=lesson_pk)

        Assignment.objects.create(
            lesson=selected_lesson,
            title=request.POST.get("title"),
            description=request.POST.get("description"),
            assignment_type=request.POST.get("assignment_type"),
            score=request.POST.get("score") or 5,
            level=request.POST.get("level"),
        )

        return redirect("admin_lesson_assignments", selected_lesson.id)

    lessons = Lesson.objects.all()

    return render(
        request,
        "admin_panel/assignment_add.html",
        {"lesson": lesson, "lessons": lessons},
    )


@superuser_required
def assignment_edit(request, id):

    assignment = get_object_or_404(Assignment, id=id)
    lessons = Lesson.objects.all()

    if request.method == 'POST':
        assignment.lesson_id = request.POST.get('lesson')
        assignment.title = request.POST.get('title')
        assignment.description = request.POST.get('description')
        assignment.score = request.POST.get('score') or 5
        assignment.level = request.POST.get('level')
        assignment.assignment_type = request.POST.get('assignment_type')
        assignment.save()

        return redirect('assignments_list')

    return render(
        request,
        'admin_panel/assignment_edit.html',
        {'assignment': assignment, 'lessons': lessons}
    )


@superuser_required
def assignment_delete(request, id):
    assignment = get_object_or_404(Assignment, id=id)
    assignment.delete()
    return redirect('assignments_list')


@login_required
def assignment_detail(request, assignment_id):

    assignment = get_object_or_404(Assignment, id=assignment_id)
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
    assignments = Assignment.objects.filter(lesson=lesson)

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

        submission.score = score
        submission.status = 'checked'
        submission.save()

        AssignmentReply.objects.create(
            submission=submission,
            mentor=request.user,
            message=message,
            score=score
        )

        profile = UserProfile.objects.filter(user=submission.student).first()
        if profile and profile.telegram_chat_id:
            send_telegram_message_to_user(
                profile.telegram_chat_id,
                f"✅ Vazifangiz tekshirildi!\n⭐ Ball: {score}"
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

    assignments = Assignment.objects.filter(lesson=lesson)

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

    if request.method == 'POST':
        Assignment.objects.create(
            lesson=lesson,
            title=request.POST.get('title'),
            description=request.POST.get('description'),
            assignment_type=request.POST.get('assignment_type'),
            score=request.POST.get('score') or 5,
            level=request.POST.get('level')
        )

        return redirect('teacher_lesson_assignments', lesson.id)

    return render(
        request,
        'teacher_panel/assignment_add.html',
        {'lesson': lesson}
    )


@teacher_or_superuser_required
def teacher_assignment_edit(request, id):

    assignment = get_object_or_404(Assignment, id=id)
    if not owns_course_or_superuser(request.user, assignment.lesson.course):
        return redirect('/')

    if request.method == 'POST':
        assignment.title = request.POST.get('title')
        assignment.description = request.POST.get('description')
        assignment.score = request.POST.get('score') or 5
        assignment.level = request.POST.get('level')
        assignment.assignment_type = request.POST.get('assignment_type')
        assignment.save()

        return redirect('teacher_lesson_assignments', assignment.lesson.id)

    return render(
        request,
        'teacher_panel/assignment_edit.html',
        {'assignment': assignment}
    )


@teacher_or_superuser_required
def teacher_assignment_delete(request, id):

    assignment = get_object_or_404(Assignment, id=id)
    if not owns_course_or_superuser(request.user, assignment.lesson.course):
        return redirect('/')

    lesson_id = assignment.lesson.id
    assignment.delete()

    return redirect('teacher_lesson_assignments', lesson_id)


@teacher_or_superuser_required
def teacher_submissions(request):

    submissions = AssignmentSubmission.objects.filter(
        assignment__lesson__course__teacher=request.user
    ).select_related('student', 'assignment')

    return render(
        request,
        'teacher_panel/submissions.html',
        {'submissions': submissions}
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
        submission.score = score
        submission.status = 'checked'
        submission.save()

        return redirect('teacher_submissions')

    return render(
        request,
        'teacher_panel/check_submission.html',
        {'submission': submission}
    )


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
