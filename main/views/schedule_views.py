from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from datetime import date, datetime, timedelta, time
from django.utils import timezone

from main.constants import LESSONS_PER_COURSE_GROUP
from main.models import (
    Assignment, ClassSchedule, Course, CourseExam, CourseProject, Lesson,
    UserProfile,
)
from main.permissions import is_admin, is_teacher
from main.services.schedule_service import generate_schedule_assignments


def _schedule_teachers():
    return User.objects.filter(
        userprofile__role__in=('teacher', 'admin')
    ).distinct().order_by('first_name', 'last_name', 'username')


def _can_manage_schedule(user):
    return user.is_superuser or is_admin(user) or is_teacher(user)


def _manage_base_template(user):
    if is_teacher(user) and not (user.is_superuser or is_admin(user)):
        return 'teacher_panel/teacher_base.html'
    return 'admin_panel/dashboard.html'


def _schedule_courses(user):
    courses = Course.objects.all().order_by('title')
    if not (user.is_superuser or is_admin(user)):
        courses = courses.filter(teacher=user)
    return courses


def _schedule_classes():
    values = UserProfile.objects.exclude(class_name='').exclude(class_name__isnull=True).values_list('class_name', flat=True).distinct()
    return [(value, value) for value in sorted(set(values), key=str.lower)]


def _schedule_topics(user):
    courses = _schedule_courses(user)
    topics = []
    lesson_counts = {}
    for lesson in Lesson.objects.filter(course__in=courses).select_related('course').order_by(
        'course__title', 'course_id', 'order', 'id',
    ):
        lesson_counts[lesson.course_id] = lesson_counts.get(lesson.course_id, 0) + 1
        topics.append((
            lesson.course.title, lesson.course_id, lesson_counts[lesson.course_id], 0,
            str(lesson.id), lesson.title,
        ))
    for model, prefix, label, rank in (
        (CourseExam, 'exam', 'Imtihon', 1),
        (CourseProject, 'project', 'Amaliy loyiha', 2),
    ):
        for item in model.objects.filter(course__in=courses).select_related('course').only(
            'id', 'title', 'group_number', 'course_id', 'course__title',
        ):
            topics.append((
                item.course.title, item.course_id,
                item.group_number * LESSONS_PER_COURSE_GROUP, rank,
                f'{prefix}:{item.id}', f'{label}: {item.title}',
            ))
    return [
        {'course_id': course_id, 'value': value, 'title': title}
        for _, course_id, _, _, value, title in sorted(topics)
    ]


def _parse_schedule_post(request, schedule=None):
    schedule_date = date.fromisoformat(request.POST.get('schedule_date'))
    start_time = time.fromisoformat(request.POST.get('start_time'))
    end_time = time.fromisoformat(request.POST.get('end_time'))
    if end_time <= start_time:
        raise ValueError('Darsning tugash vaqti boshlanish vaqtidan keyin bo‘lishi kerak.')
    weekday = int(request.POST.get('weekday') or schedule_date.isoweekday())
    if schedule_date.isoweekday() != weekday:
        raise ValueError('Tanlangan sana va hafta kuni bir-biriga mos kelishi kerak.')

    course_id = request.POST.get('course')
    topic = request.POST.get('lesson', '')
    course = get_object_or_404(Course, id=course_id) if course_id else None
    lesson = exam = project = None
    if topic.startswith('exam:') or topic.startswith('project:'):
        kind, _, activity_id = topic.partition(':')
        if not activity_id.isdigit() or not course:
            raise ValueError('Tanlangan mavzu noto‘g‘ri.')
        if not _schedule_courses(request.user).filter(id=course.id).exists():
            raise ValueError('Tanlangan kursga ruxsatingiz yo‘q.')
        if kind == 'exam':
            exam = CourseExam.objects.filter(id=activity_id, course=course).first()
            if not exam:
                raise ValueError('Tanlangan imtihon kursga tegishli emas.')
        else:
            project = CourseProject.objects.filter(id=activity_id, course=course).first()
            if not project:
                raise ValueError('Tanlangan loyiha kursga tegishli emas.')
    elif topic:
        if not topic.isdigit():
            raise ValueError('Tanlangan mavzu noto‘g‘ri.')
        lesson = get_object_or_404(Lesson, id=topic)
    assignment_ids = list(dict.fromkeys(
        assignment_id
        for assignment_id in request.POST.getlist('assignment_templates')
        if assignment_id
    ))
    assignment_templates = list(
        Assignment.objects.filter(
            id__in=assignment_ids,
            schedule__isnull=True,
        )
    )

    if lesson and course and lesson.course_id != course.id:
        raise ValueError('Tanlangan mavzu kursga tegishli emas.')
    if len(assignment_templates) != len(assignment_ids):
        raise ValueError('Tanlangan vazifalardan biri topilmadi.')
    if assignment_templates and not lesson:
        raise ValueError('Vazifalarni tanlashdan oldin mavzuni tanlang.')
    if any(
        assignment.lesson_id != lesson.id
        for assignment in assignment_templates
    ):
        raise ValueError('Tanlangan vazifalar mavzuga tegishli emas.')

    if schedule is None:
        schedule = ClassSchedule()
    schedule.schedule_date = schedule_date
    schedule.weekday = weekday
    schedule.start_time = start_time
    schedule.end_time = end_time
    schedule.period = int(request.POST.get('period'))
    schedule.course = course
    schedule.subject = course.title if course else request.POST.get('subject', '').strip()
    schedule.class_name = request.POST.get('class_name', '').strip()
    schedule.lesson = lesson
    schedule.exam = exam
    schedule.project = project
    schedule.auto_assignment = (
        request.POST.get('auto_assignment') == 'on' and not (exam or project)
    )
    if assignment_templates:
        schedule.assignment_title = assignment_templates[0].title
        schedule.assignment_description = assignment_templates[0].description
    else:
        schedule.assignment_title = request.POST.get('assignment_title', '').strip()
        schedule.assignment_description = request.POST.get('assignment_description', '').strip()
    schedule.deadline_days = int(request.POST.get('deadline_days') or 7)
    schedule.is_active = request.POST.get('is_active') == 'on'
    return schedule, assignment_templates


def _selected_assignment_ids(request, schedule=None):
    if request.method == 'POST':
        return request.POST.getlist('assignment_templates')
    if schedule:
        return [
            str(assignment_id)
            for assignment_id in schedule.assignment_templates.values_list(
                'id',
                flat=True,
            )
        ]
    return []


@login_required
def schedule_list(request):
    if not _can_manage_schedule(request.user):
        return redirect('student_schedule')

    schedules = ClassSchedule.objects.select_related(
        'teacher',
        'course',
        'lesson',
        'lesson__course',
        'exam',
        'project',
    )
    if not (request.user.is_superuser or is_admin(request.user)):
        schedules = schedules.filter(teacher=request.user)

    is_manager = request.user.is_superuser or is_admin(request.user)
    teacher_options = _schedule_teachers() if is_manager else []
    class_options = sorted(
        {
            value for value in schedules.values_list('class_name', flat=True)
            if value
        },
        key=str.lower,
    )

    selected_weekday = request.GET.get('weekday', '').strip()
    selected_class = request.GET.get('class_name', '').strip()
    selected_teacher = request.GET.get('teacher', '').strip()

    if selected_weekday.isdigit():
        schedules = schedules.filter(weekday=int(selected_weekday))
    else:
        selected_weekday = ''
    if selected_class:
        schedules = schedules.filter(class_name=selected_class)
    if is_manager and selected_teacher.isdigit():
        schedules = schedules.filter(teacher_id=int(selected_teacher))
    else:
        selected_teacher = ''

    return render(request, 'schedule/schedule_list.html', {
        'schedules': schedules,
        'weekday_choices': ClassSchedule.WEEKDAY_CHOICES,
        'class_options': class_options,
        'teacher_options': teacher_options,
        'selected_weekday': selected_weekday,
        'selected_class': selected_class,
        'selected_teacher': selected_teacher,
        'has_filters': bool(selected_weekday or selected_class or selected_teacher),
        'can_add_schedule': True,
        'base_template': _manage_base_template(request.user),
    })


@login_required
def schedule_add(request):
    if not _can_manage_schedule(request.user):
        return redirect('student_schedule')

    if request.method == 'POST':
        teacher = request.user
        if request.user.is_superuser or is_admin(request.user):
            teacher = get_object_or_404(User, id=request.POST.get('teacher'))

        try:
            schedule, assignment_templates = _parse_schedule_post(request)
            schedule.teacher = teacher
            schedule.full_clean()
            schedule.save()
            schedule.assignment_templates.set(assignment_templates)
            generate_schedule_assignments(schedule)
        except Exception as exc:
            messages.error(request, f'Dars jadvalini saqlab bo‘lmadi: {exc}')
        else:
            messages.success(request, 'Dars jadvali saqlandi va vazifalar tekshirildi.')
            return redirect('schedule_list')

    selected_topic = request.POST.get('lesson', '') if request.method == 'POST' else ''
    return render(request, 'schedule/schedule_form.html', {
        'schedule': None,
        'teachers': _schedule_teachers(),
        'courses': _schedule_courses(request.user),
        'topics': _schedule_topics(request.user),
        'selected_topic': selected_topic,
        'is_activity_selected': selected_topic.startswith(('exam:', 'project:')),
        'assignments': Assignment.objects.filter(
            schedule__isnull=True,
        ).select_related(
            'lesson',
            'lesson__course',
        ).order_by(
            'lesson__course__title',
            'lesson__order',
            'title',
        ),
        'selected_assignment_ids': _selected_assignment_ids(request),
        'classes': _schedule_classes(),
        'weekday_choices': ClassSchedule.WEEKDAY_CHOICES,
        'period_choices': ClassSchedule.PERIOD_CHOICES,
        'base_template': _manage_base_template(request.user),
    })


@login_required
def schedule_edit(request, schedule_id):
    if not _can_manage_schedule(request.user):
        return redirect('student_schedule')

    schedule = get_object_or_404(ClassSchedule.objects.select_related('teacher', 'lesson'), id=schedule_id)
    if not (request.user.is_superuser or is_admin(request.user)) and schedule.teacher_id != request.user.id:
        return redirect('schedule_list')

    if request.method == 'POST':
        teacher = schedule.teacher
        if request.user.is_superuser or is_admin(request.user):
            teacher = get_object_or_404(User, id=request.POST.get('teacher'))

        try:
            schedule, assignment_templates = _parse_schedule_post(
                request,
                schedule,
            )
            schedule.teacher = teacher
            schedule.full_clean()
            schedule.save()
            schedule.assignment_templates.set(assignment_templates)
            generate_schedule_assignments(schedule)
        except Exception as exc:
            messages.error(request, f'Dars jadvalini yangilab bo‘lmadi: {exc}')
        else:
            messages.success(request, 'Dars jadvali yangilandi.')
            return redirect('schedule_list')

    selected_topic = (
        request.POST.get('lesson', '') if request.method == 'POST'
        else f'exam:{schedule.exam_id}' if schedule.exam_id
        else f'project:{schedule.project_id}' if schedule.project_id
        else str(schedule.lesson_id) if schedule.lesson_id else ''
    )
    return render(request, 'schedule/schedule_form.html', {
        'schedule': schedule,
        'teachers': _schedule_teachers(),
        'courses': _schedule_courses(request.user),
        'topics': _schedule_topics(request.user),
        'selected_topic': selected_topic,
        'is_activity_selected': selected_topic.startswith(('exam:', 'project:')),
        'assignments': Assignment.objects.filter(
            schedule__isnull=True,
        ).select_related(
            'lesson',
            'lesson__course',
        ).order_by(
            'lesson__course__title',
            'lesson__order',
            'title',
        ),
        'selected_assignment_ids': _selected_assignment_ids(request, schedule),
        'classes': _schedule_classes(),
        'weekday_choices': ClassSchedule.WEEKDAY_CHOICES,
        'period_choices': ClassSchedule.PERIOD_CHOICES,
        'base_template': _manage_base_template(request.user),
    })


@login_required
def schedule_delete(request, schedule_id):
    if not _can_manage_schedule(request.user):
        return redirect('student_schedule')

    schedule = get_object_or_404(ClassSchedule, id=schedule_id)
    if not (request.user.is_superuser or is_admin(request.user)) and schedule.teacher_id != request.user.id:
        return redirect('schedule_list')

    if request.method == 'POST':
        schedule.delete()
        messages.success(request, 'Dars jadvali o‘chirildi.')
    return redirect('schedule_list')


@login_required
def schedule_generate(request):
    if not _can_manage_schedule(request.user):
        return redirect('student_schedule')

    schedules = ClassSchedule.objects.all()
    if not (request.user.is_superuser or is_admin(request.user)):
        schedules = schedules.filter(teacher=request.user)

    created = sum(generate_schedule_assignments(schedule) for schedule in schedules)
    messages.success(request, f'{created} ta jadvalga oid vazifa tayyorlandi.')
    return redirect('schedule_list')


@login_required
def student_schedule(request):
    profile = getattr(request.user, 'userprofile', None)
    class_name = getattr(profile, 'class_name', '').strip()
    schedules = ClassSchedule.objects.select_related('teacher', 'lesson', 'lesson__course', 'exam', 'project').filter(
        is_active=True,
        class_name__iexact=class_name,
    ) if class_name else ClassSchedule.objects.none()

    schedule_cards = []
    if class_name:
        schedules = schedules.select_related('course').prefetch_related(
            'assignment_templates',
            'assignments',
        )
        for schedule in schedules:
            assignments = []
            if schedule.schedule_date and schedule.lesson_id:
                assignments = list(
                    schedule.assignments.filter(
                        scheduled_for=schedule.schedule_date,
                        target_class_name__iexact=class_name,
                        lesson_id=schedule.lesson_id,
                    ).order_by('deadline', 'title')
                )

            if not assignments and schedule.lesson_id:
                assignments = [
                    template
                    for template in schedule.assignment_templates.all()
                    if (
                        template.lesson_id == schedule.lesson_id
                        and (
                            not template.target_class_name
                            or template.target_class_name.lower() == class_name.lower()
                        )
                    )
                ]

            assignment_items = []
            for assignment in assignments:
                display_deadline = None
                if schedule.schedule_date:
                    deadline_date = schedule.schedule_date + timedelta(
                        days=max(schedule.deadline_days, 1)
                    )
                    deadline_time = schedule.start_time or time(8, 0)
                    naive_deadline = datetime.combine(deadline_date, deadline_time)
                    display_deadline = timezone.make_aware(
                        naive_deadline,
                        timezone.get_current_timezone(),
                    )
                else:
                    display_deadline = assignment.deadline
                assignment_items.append({
                    'assignment': assignment,
                    'deadline': display_deadline,
                })

            schedule_cards.append({
                'schedule': schedule,
                'assignments': assignment_items,
            })

    return render(request, 'schedule/student_schedule.html', {
        'schedule_cards': schedule_cards,
        'class_name': class_name,
        'weekday_choices': dict(ClassSchedule.WEEKDAY_CHOICES),
    })
