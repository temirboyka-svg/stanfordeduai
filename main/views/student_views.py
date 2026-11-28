from .common import *

from main.services.statistics_service import (
    student_dashboard_statistics,
)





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
def student_assignments(request):

    assignments = Assignment.objects.filter(
        lesson__course__courseenrollment__student=request.user,
        lesson__course__courseenrollment__status='approved'
    ).distinct()

    return render(
        request,
        'student_panel/assignments.html',
        {
            'assignments': assignments
        }
    )