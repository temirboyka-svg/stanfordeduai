from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from main.constants import LESSONS_PER_COURSE_GROUP
from main.models import (
    Course,
    CourseEnrollment,
    CourseProject,
    Lesson,
)
from main.permissions import is_student, owns_course_or_superuser, teacher_or_superuser_required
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
        CourseProject.objects.filter(course=course)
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
            'template': get_course_project_template(
                group_number,
                group_lessons,
            ),
        })
    project_templates = {
        str(group['number']): group['template']
        for group in groups
        if not group['exists']
    }

    return render(
        request,
        'teacher_panel/course_projects.html',
        {
            'course': course,
            'projects': projects,
            'groups': groups,
            'project_templates': project_templates,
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

    enrollment = CourseEnrollment.objects.filter(
        student=request.user,
        course=project.course,
        status='approved',
    ).exists()
    if not enrollment:
        messages.warning(
            request,
            'Loyihani ko‘rish uchun kursga yozilishingiz tasdiqlangan bo‘lishi kerak.',
        )
        return redirect('course_detail', project.course_id)

    return render(
        request,
        'courses/project_detail.html',
        {'project': project},
    )
