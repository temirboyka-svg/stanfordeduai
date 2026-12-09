from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from main.models import ClassSchedule, Course, Lesson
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


@login_required
def schedule_list(request):
    if not _can_manage_schedule(request.user):
        return redirect('student_schedule')

    schedules = ClassSchedule.objects.select_related('teacher', 'lesson', 'lesson__course')
    if not (request.user.is_superuser or is_admin(request.user)):
        schedules = schedules.filter(teacher=request.user)

    return render(request, 'schedule/schedule_list.html', {
        'schedules': schedules,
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
            schedule = ClassSchedule(
                teacher=teacher,
                weekday=int(request.POST.get('weekday')),
                period=int(request.POST.get('period')),
                subject=request.POST.get('subject', '').strip(),
                class_name=request.POST.get('class_name', '').strip(),
                lesson_id=request.POST.get('lesson') or None,
                auto_assignment=request.POST.get('auto_assignment') == 'on',
                assignment_title=request.POST.get('assignment_title', '').strip(),
                assignment_description=request.POST.get('assignment_description', '').strip(),
                deadline_days=int(request.POST.get('deadline_days') or 7),
                is_active=request.POST.get('is_active') == 'on',
            )
            schedule.full_clean()
            schedule.save()
        except Exception as exc:
            messages.error(request, f'Dars jadvalini saqlab bo‘lmadi: {exc}')
        else:
            messages.success(request, 'Dars jadvali saqlandi va vazifalar tekshirildi.')
            return redirect('schedule_list')

    return render(request, 'schedule/schedule_form.html', {
        'schedule': None,
        'teachers': _schedule_teachers(),
        'lessons': Lesson.objects.select_related('course').order_by('course__title', 'order'),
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

        schedule.teacher = teacher
        schedule.weekday = int(request.POST.get('weekday'))
        schedule.period = int(request.POST.get('period'))
        schedule.subject = request.POST.get('subject', '').strip()
        schedule.class_name = request.POST.get('class_name', '').strip()
        schedule.lesson_id = request.POST.get('lesson') or None
        schedule.auto_assignment = request.POST.get('auto_assignment') == 'on'
        schedule.assignment_title = request.POST.get('assignment_title', '').strip()
        schedule.assignment_description = request.POST.get('assignment_description', '').strip()
        schedule.deadline_days = int(request.POST.get('deadline_days') or 7)
        schedule.is_active = request.POST.get('is_active') == 'on'

        try:
            schedule.full_clean()
            schedule.save()
        except Exception as exc:
            messages.error(request, f'Dars jadvalini yangilab bo‘lmadi: {exc}')
        else:
            messages.success(request, 'Dars jadvali yangilandi.')
            return redirect('schedule_list')

    return render(request, 'schedule/schedule_form.html', {
        'schedule': schedule,
        'teachers': _schedule_teachers(),
        'lessons': Lesson.objects.select_related('course').order_by('course__title', 'order'),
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
    schedules = ClassSchedule.objects.select_related('teacher', 'lesson', 'lesson__course').filter(
        is_active=True,
        class_name__iexact=class_name,
    ) if class_name else ClassSchedule.objects.none()

    return render(request, 'schedule/student_schedule.html', {
        'schedules': schedules,
        'class_name': class_name,
        'weekday_choices': dict(ClassSchedule.WEEKDAY_CHOICES),
    })
