from .common import *
from django.db.models import Q

from main.services.statistics_service import (
    student_dashboard_statistics,
)
from main.models import TeacherRecognitionReward
from main.models import TeacherManualPenalty





@login_required
def student_dashboard(request):

    context = student_dashboard_statistics(
        request.user
    )

    return render(

        request,

        "student_panel/dashboard.html",

        context

    )


@student_required
def student_rewards(request):
    rewards = TeacherRecognitionReward.objects.filter(
        student=request.user,
    ).select_related(
        'teacher',
        'approved_by',
    )
    approved_total = sum(
        reward.reward_points
        for reward in rewards
        if reward.status == 'approved'
    )
    return render(
        request,
        'student_panel/rewards.html',
        {
            'rewards': rewards,
            'approved_total': approved_total,
            'pending_count': rewards.filter(status='pending').count(),
        },
    )


@student_required
def student_penalties(request):
    penalties = TeacherManualPenalty.objects.filter(
        student=request.user,
    ).select_related(
        'teacher',
        'approved_by',
    )
    approved_total = sum(
        penalty.penalty_points
        for penalty in penalties
        if penalty.status == 'approved'
    )
    return render(
        request,
        'student_panel/penalties.html',
        {
            'penalties': penalties,
            'approved_total': approved_total,
            'pending_count': penalties.filter(status='pending').count(),
        },
    )


@login_required
def student_courses(request):

    enrollments = CourseEnrollment.objects.filter(
        student=request.user,
        status='approved'
    )

    return render(
        request,
        'student_panel/courses.html',
        {
            'enrollments': enrollments
        }
    )


@login_required
def student_available_courses(request):
    pending_or_approved_course_ids = CourseEnrollment.objects.filter(
        student=request.user,
        status__in=('pending', 'approved'),
    ).values_list('course_id', flat=True)

    courses = Course.objects.exclude(
        id__in=pending_or_approved_course_ids
    ).select_related('teacher').order_by('title')

    rejected_enrollments = {
        enrollment.course_id: enrollment
        for enrollment in CourseEnrollment.objects.filter(
            student=request.user,
            status='rejected',
        ).select_related('course')
    }

    return render(
        request,
        'student_panel/available_courses.html',
        {
            'courses': courses,
            'rejected_enrollments': rejected_enrollments,
        }
    )

@login_required
def student_assignments(request):

    assignments = Assignment.objects.filter(
        lesson__course__courseenrollment__student=request.user,
        lesson__course__courseenrollment__status='approved'
    ).filter(
        Q(target_class_name='')
        | Q(
            target_class_name__iexact=getattr(
                getattr(request.user, 'userprofile', None),
                'class_name',
                '',
            )
        )
    ).filter(
        Q(available_at__isnull=True)
        | Q(available_at__lte=timezone.now())
    ).distinct()
    from main.services.deadline_service import (
        recompute_student_assignment_penalties,
    )
    from main.services.discipline_service import (
        recompute_student_discipline_penalties,
    )
    deadline_penalties = recompute_student_assignment_penalties(request.user)
    discipline_penalties = recompute_student_discipline_penalties(request.user)

    return render(
        request,
        'student_panel/assignments.html',
        {
            'assignments': assignments,
            'deadline_penalties': deadline_penalties,
            'deadline_penalty_total': sum(
                penalty.penalty_points
                for penalty in deadline_penalties
            ),
            'discipline_penalties': discipline_penalties,
            'discipline_penalty_total': sum(
                penalty.penalty_points
                for penalty in discipline_penalties
            ),
        }
    )