import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from main.constants import LESSONS_PER_COURSE_GROUP
from main.models import (
    Course,
    CourseEnrollment,
    CourseProject,
    CourseProjectClassPermission,
    CourseProjectSubmission,
    Lesson,
    UserProfile,
)
from main.permissions import is_student, owns_course_or_superuser, teacher_or_superuser_required
from main.services.compiler_service import CompilerServiceError, run_compiler
from main.services.project_templates import get_course_project_template


def _project_form_values(request, project=None):
    values = {
        'title': request.POST.get(
            'title',
            project.title if project else '',
        ).strip(),
        'theory': request.POST.get(
            'theory',
            project.theory if project else '',
        ).strip(),
        'description': request.POST.get(
            'description',
            project.description if project else '',
        ).strip(),
        'solution': request.POST.get(
            'solution',
            project.solution if project else '',
        ).strip(),
    }
    return values


def _has_project_content(values):
    return all(values.values())


def _project_language(course):
    return 'python' if course.show_compiler else 'cpp'


def _student_has_project_access(user, project):
    if not is_student(user):
        return False
    enrollment = CourseEnrollment.objects.filter(
        student=user,
        course=project.course,
        status='approved',
    ).exists()
    class_name = getattr(
        getattr(user, 'userprofile', None),
        'class_name',
        '',
    ).strip()
    return bool(
        enrollment
        and class_name
        and project.is_active
        and CourseProjectClassPermission.objects.filter(
            project=project,
            class_name__iexact=class_name,
        ).exists()
    )


@teacher_or_superuser_required
def teacher_course_projects(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    lessons = list(
        Lesson.objects.filter(course=course).order_by('order', 'id')
    )
    group_count = len(lessons) // LESSONS_PER_COURSE_GROUP
    projects = list(
        CourseProject.objects.filter(course=course).annotate(
            submission_count=Count('submissions'),
        ).prefetch_related('class_permissions')
    )
    existing_groups = {project.group_number for project in projects}
    groups = []
    for group_number in range(1, group_count + 1):
        start = (group_number - 1) * LESSONS_PER_COURSE_GROUP
        group_lessons = lessons[
            start:start + LESSONS_PER_COURSE_GROUP
        ]
        groups.append({
            'number': group_number,
            'lessons': group_lessons,
            'exists': group_number in existing_groups,
            'template': (
                {'title': '', 'theory': '', 'description': '', 'solution': ''}
                if _project_language(course) == 'python'
                else get_course_project_template(group_number, group_lessons)
            ),
        })
    project_templates = {
        str(group['number']): group['template']
        for group in groups
        if not group['exists']
    }
    class_names = UserProfile.objects.filter(
        user__courseenrollment__course=course,
        user__courseenrollment__status='approved',
    ).exclude(
        class_name='',
    ).values_list(
        'class_name',
        flat=True,
    ).distinct().order_by('class_name')

    return render(
        request,
        'teacher_panel/course_projects.html',
        {
            'course': course,
            'projects': projects,
            'groups': groups,
            'project_templates': project_templates,
            'class_names': class_names,
        },
    )


@teacher_or_superuser_required
@require_POST
def teacher_project_add(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    try:
        group_number = int(request.POST.get('group_number', ''))
    except (TypeError, ValueError):
        group_number = 0

    values = _project_form_values(request)
    group_count = (
        Lesson.objects.filter(course=course).count()
        // LESSONS_PER_COURSE_GROUP
    )
    if not 1 <= group_number <= group_count:
        messages.error(request, '4 ta darsli loyiha guruhini tanlang.')
    elif not _has_project_content(values):
        messages.error(
            request,
            'Loyiha nomi, nazariyasi, topshirig‘i va yechimini to‘ldiring.',
        )
    elif CourseProject.objects.filter(
        course=course,
        group_number=group_number,
    ).exists():
        messages.error(request, 'Bu darslar guruhi uchun loyiha mavjud.')
    else:
        CourseProject.objects.create(
            course=course,
            group_number=group_number,
            **values,
        )
        messages.success(request, 'Amaliy loyiha yaratildi.')
    return redirect('teacher_course_projects', course.id)


@teacher_or_superuser_required
@require_POST
def teacher_project_edit(request, project_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course'),
        id=project_id,
    )
    if not owns_course_or_superuser(request.user, project.course):
        return redirect('/')

    values = _project_form_values(request, project)
    if not _has_project_content(values):
        messages.error(
            request,
            'Loyiha nomi, nazariyasi, topshirig‘i va yechimini to‘ldiring.',
        )
    else:
        for field, value in values.items():
            setattr(project, field, value)
        project.is_active = request.POST.get('is_active') == 'on'
        project.save(update_fields=(*values.keys(), 'is_active'))
        messages.success(request, 'Amaliy loyiha yangilandi.')
    return redirect('teacher_course_projects', project.course_id)


@teacher_or_superuser_required
@require_POST
def teacher_project_delete(request, project_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course'),
        id=project_id,
    )
    if not owns_course_or_superuser(request.user, project.course):
        return redirect('/')
    course_id = project.course_id
    project.delete()
    messages.success(request, 'Amaliy loyiha o‘chirildi.')
    return redirect('teacher_course_projects', course_id)


@teacher_or_superuser_required
@require_POST
def teacher_project_grant_class(request, project_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course'),
        id=project_id,
    )
    if not owns_course_or_superuser(request.user, project.course):
        return redirect('/')

    class_name = request.POST.get('class_name', '').strip()
    class_exists = UserProfile.objects.filter(
        user__courseenrollment__course=project.course,
        user__courseenrollment__status='approved',
        class_name__iexact=class_name,
    ).exists()
    if not class_name or not class_exists:
        messages.error(request, 'Kursga tasdiqlangan o‘quvchilari bor sinfni tanlang.')
    else:
        CourseProjectClassPermission.objects.get_or_create(
            project=project,
            class_name=class_name,
            defaults={'granted_by': request.user},
        )
        messages.success(request, f'{class_name} sinfiga loyiha ochildi.')
    return redirect('teacher_course_projects', project.course_id)


@teacher_or_superuser_required
@require_POST
def teacher_project_revoke_class(request, project_id, permission_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course'),
        id=project_id,
    )
    if not owns_course_or_superuser(request.user, project.course):
        return redirect('/')
    permission = get_object_or_404(
        CourseProjectClassPermission,
        id=permission_id,
        project=project,
    )
    permission.delete()
    messages.success(request, 'Sinfning loyiha ruxsati bekor qilindi.')
    return redirect('teacher_course_projects', project.course_id)


@teacher_or_superuser_required
def teacher_project_submissions(request, project_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course'),
        id=project_id,
    )
    if not owns_course_or_superuser(request.user, project.course):
        return redirect('/')

    submissions = CourseProjectSubmission.objects.filter(
        project=project,
    ).select_related(
        'student',
        'graded_by',
    )
    return render(
        request,
        'teacher_panel/project_submissions.html',
        {
            'project': project,
            'submissions': submissions,
        },
    )


@teacher_or_superuser_required
@require_POST
def teacher_grade_project_submission(request, submission_id):
    submission = get_object_or_404(
        CourseProjectSubmission.objects.select_related(
            'project',
            'project__course',
        ),
        id=submission_id,
    )
    if not owns_course_or_superuser(request.user, submission.project.course):
        return redirect('/')

    try:
        score = int(request.POST.get('score', ''))
    except (TypeError, ValueError):
        score = -1
    feedback = request.POST.get('teacher_feedback', '').strip()
    if not 0 <= score <= 100:
        messages.error(request, 'Bahoni 0 dan 100 gacha kiriting.')
    elif len(feedback) > 5000:
        messages.error(request, 'Izoh 5000 belgidan oshmasligi kerak.')
    else:
        submission.score = score
        submission.teacher_feedback = feedback
        submission.status = 'graded'
        submission.graded_by = request.user
        submission.graded_at = timezone.now()
        submission.save(update_fields=(
            'score',
            'teacher_feedback',
            'status',
            'graded_by',
            'graded_at',
        ))
        messages.success(request, 'Loyiha bahosi saqlandi.')
    return redirect(
        'teacher_project_submissions',
        submission.project_id,
    )


@login_required
def course_project_detail(request, project_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course').defer('solution'),
        id=project_id,
        is_active=True,
    )
    if not is_student(request.user):
        if owns_course_or_superuser(request.user, project.course):
            return redirect('teacher_course_projects', project.course_id)
        return redirect('course_detail', project.course_id)

    if not _student_has_project_access(request.user, project):
        messages.warning(
            request,
            'Loyihani ochish uchun o‘qituvchingiz sinfingizga ruxsat berishi kerak.',
        )
        return redirect('course_detail', project.course_id)

    language = _project_language(project.course)
    return render(
        request,
        'courses/project_detail.html',
        {
            'project': project,
            'submissions': CourseProjectSubmission.objects.filter(
                project=project,
                student=request.user,
            ),
            'backend_configured': bool(settings.JUDGE0_API_URL),
            'project_language': language,
            'starter_code': (
                'print("Salom, dunyo!")'
                if language == 'python'
                else 'int main() {\n    \n    return 0;\n}'
            ),
        },
    )


@login_required
@require_POST
def course_project_submit(request, project_id):
    project = get_object_or_404(
        CourseProject.objects.select_related('course'),
        id=project_id,
        is_active=True,
    )
    if not _student_has_project_access(request.user, project):
        return JsonResponse(
            {'error': 'Loyihani topshirish uchun sinfingizga ruxsat kerak.'},
            status=403,
        )

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {'error': 'So‘rov ma’lumotlari noto‘g‘ri.'},
            status=400,
        )
    if not isinstance(payload, dict):
        return JsonResponse(
            {'error': 'So‘rov ma’lumotlari noto‘g‘ri.'},
            status=400,
        )

    source_code = payload.get('source_code')
    stdin = payload.get('stdin', '')
    language = _project_language(project.course)
    if not isinstance(source_code, str) or not source_code.strip():
        name = 'Python' if language == 'python' else 'C++'
        return JsonResponse({'error': f'Avval {name} kod yozing.'}, status=400)
    if not isinstance(stdin, str):
        return JsonResponse(
            {'error': 'Kiritish ma’lumoti matn bo‘lishi kerak.'},
            status=400,
        )
    if len(source_code) > 50000 or len(stdin) > 10000:
        return JsonResponse(
            {'error': 'Kod yoki kiritish ma’lumoti juda uzun.'},
            status=413,
        )

    try:
        result = run_compiler(language, source_code, stdin)
    except CompilerServiceError as error:
        return JsonResponse(
            {'error': str(error)},
            status=error.status_code,
        )

    submission = CourseProjectSubmission.objects.create(
        project=project,
        student=request.user,
        source_code=source_code,
        stdin=stdin,
        stdout=result['stdout'],
        stderr=result['stderr'],
        compile_output=result['compile_output'],
        compiler_status=result['status'],
    )
    return JsonResponse({
        'submission_id': submission.id,
        'stdout': result['stdout'],
        'stderr': result['stderr'],
        'compile_output': result['compile_output'],
        'status': result['status'],
        'submitted_at': submission.submitted_at.isoformat(),
    })
