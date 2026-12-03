from urllib.parse import urlencode

from .common import *
from main.permissions import superuser_required, teacher_required
from main.services.statistics_service import build_results_ranking
from main.services.student_export import build_excel_workbook
from main.models import Certificate, RankingRewardAward, RankingRewardCampaign
from main.services.ranking_reward_service import process_ranking_reward_campaign


@login_required(login_url='/login/')
def dashboard_view(request):

    courses = Course.objects.all()

    total_lessons = Lesson.objects.count()

    completed_lessons = LessonProgress.objects.filter(

        user=request.user,

        completed=True

    ).count()

    progress = 0

    remaining_progress = 100

    if total_lessons > 0:

        progress = int(
            completed_lessons * 100
            / total_lessons
        )

        remaining_progress = (
            100 - progress
        )

    # HAR BIR KURS UCHUN PROGRESS

    courses_progress = []

    for course in courses:

        course_total = Lesson.objects.filter(
            course=course
        ).count()

        course_completed = LessonProgress.objects.filter(

            user=request.user,

            lesson__course=course,

            completed=True

        ).count()

        course_progress = 0

        if course_total > 0:

            course_progress = int(

                course_completed * 100
                / course_total

            )

        courses_progress.append({

            'course': course,

            'total': course_total,

            'completed': course_completed,

            'progress': course_progress

        })

    return render(

        request,

        'core/dashboard.html',

        {

            'courses': courses,

            'total_lessons': total_lessons,

            'completed_lessons': completed_lessons,

            'progress': progress,

            'remaining_progress': remaining_progress,

            'courses_progress': courses_progress

        }

    )



def leaderboard(request):
    leaders = Result.objects.order_by('-percentage')[:10]

    return render(request, 'core/leaderboard.html', {

        'leaders': leaders

    })



@superuser_required
def results_list(request):

    context = build_results_ranking()

    return render(

        request,

        'admin_panel/results.html',

        context

    )


@superuser_required
def ai_statistics(request):

    students_count = UserProfile.objects.filter(role='student').count()

    courses_count = Course.objects.count()

    lessons_count = Lesson.objects.count()

    questions_count = LessonQuestion.objects.count()

    assignments_count = AssignmentSubmission.objects.count()

    checked_assignments = AssignmentSubmission.objects.filter(
        status='checked'
    ).count()

    top_lessons = Lesson.objects.annotate(
        question_count=Count('lessonquestion')
    ).order_by(
        '-question_count'
    )[:5]



    context = {

        'students_count': students_count,

        'courses_count': courses_count,

        'lessons_count': lessons_count,

        'questions_count': questions_count,

        'assignments_count': assignments_count,

        'checked_assignments': checked_assignments,

        'top_lessons': top_lessons,

    }

    return render(
        request,
        'admin_panel/ai_statistics.html',
        context
    )


@superuser_required
def course_ratings(request):

    courses = Course.objects.all()

    course_stats = []

    for course in courses:

        results = Result.objects.filter(
            lesson__course=course
        )

        avg_test = results.aggregate(
            Avg('percentage')
        )['percentage__avg'] or 0

        submissions = AssignmentSubmission.objects.filter(
            assignment__lesson__course=course,
            status='checked'
        )

        avg_assignment = average_assignment_percentage(submissions)

        overall = (
            avg_test * 0.6
        ) + (
            avg_assignment * 0.4
        )

        course_stats.append({

            'course': course,

            'test_avg': round(avg_test,1),

            'assignment_avg': round(avg_assignment,1),

            'overall': round(overall,1)

        })

    course_stats.sort(
        key=lambda x: x['overall'],
        reverse=True
    )

    return render(

        request,

        'admin_panel/course_ratings.html',

        {

            'course_stats': course_stats

        }

    )



@superuser_required
def lesson_ratings(request):

    lessons = Lesson.objects.select_related(
        'course'
    )

    lesson_stats = []

    for lesson in lessons:

        test_avg = Result.objects.filter(
            lesson=lesson
        ).aggregate(
            Avg('percentage')
        )['percentage__avg'] or 0

        assignment_submissions = AssignmentSubmission.objects.filter(
            assignment__lesson=lesson,
            status='checked'
        ).select_related('assignment')
        assignment_avg = average_assignment_percentage(
            assignment_submissions
        )

        questions_count = LessonQuestion.objects.filter(
            lesson=lesson
        ).count()

        activity_score = min(
            questions_count * 5,
            100
        )

        overall = (

            test_avg * 0.6

            +

            assignment_avg * 0.3

            +

            activity_score * 0.1

        )

        lesson_stats.append({

            'lesson': lesson,

            'course': lesson.course,

            'test_avg': round(
                test_avg,
                1
            ),

            'assignment_avg': round(
                assignment_avg,
                1
            ),

            'questions_count': questions_count,

            'overall': round(
                overall,
                1
            )

        })

    lesson_stats.sort(
        key=lambda x: x['overall'],
        reverse=True
    )

    return render(

        request,

        'admin_panel/lesson_ratings.html',

        {

            'lesson_stats': lesson_stats

        }

    )



@superuser_required
def mentor_ratings(request):

    mentors = User.objects.filter(
        userprofile__role='mentor'
    )

    mentor_stats = []

    for mentor in mentors:

        students_count = MentorStudent.objects.filter(
            mentor=mentor
        ).count()

        answers_count = LessonAnswer.objects.filter(
            mentor=mentor
        ).count()

        checked_assignments = AssignmentReply.objects.filter(
            mentor=mentor
        ).count()

        mentor_students = MentorStudent.objects.filter(
            mentor=mentor
        ).values_list(
            'student_id',
            flat=True
        )

        avg_result = Result.objects.filter(
            user_id__in=mentor_students
        ).aggregate(
            Avg('percentage')
        )['percentage__avg'] or 0

        overall = (

            min(students_count * 5, 100) * 0.2

            +

            min(answers_count * 2, 100) * 0.3

            +

            min(checked_assignments * 2, 100) * 0.3

            +

            avg_result * 0.2

        )

        mentor_stats.append({

            'mentor': mentor,

            'students_count': students_count,

            'answers_count': answers_count,

            'checked_assignments': checked_assignments,

            'avg_result': round(avg_result,1),

            'overall': round(overall,1)

        })

    mentor_stats.sort(
        key=lambda x: x['overall'],
        reverse=True
    )

    return render(

        request,

        'admin_panel/mentor_ratings.html',

        {

            'mentor_stats': mentor_stats

        }

    )



@login_required
def student_dashboard(request):

    courses_count = CourseEnrollment.objects.filter(
        student=request.user,
        status='approved'
    ).count()

    total_assignments = Assignment.objects.filter(
        lesson__course__courseenrollment__student=request.user,
        lesson__course__courseenrollment__status='approved'
    ).distinct().count()

    submitted_assignments = AssignmentSubmission.objects.filter(
        student=request.user
    ).values(
        'assignment_id'
    ).distinct().count()

    certificates_count = Certificate.objects.filter(
        user=request.user
    ).count()

    completed_percent = 0

    return render(
        request,
        'student_panel/dashboard.html',
        {
            'courses_count': courses_count,
            'total_assignments': total_assignments,
            'submitted_assignments': submitted_assignments,
            'certificates_count': certificates_count,
            'completed_percent': completed_percent,
        }
    )


def _teacher_statistics_filter_values(data):
    return {
        'class_name': data.get('class_name', '').strip(),
        'course_id': data.get('course_id', '').strip(),
        'club_memberships': data.get('club_memberships', '').strip(),
    }


def _teacher_statistics_context(request):
    from main.models import CourseEnrollment
    from main.services.discipline_service import recompute_student_discipline_penalties
    from main.services.deadline_service import recompute_student_assignment_penalties

    filters = _teacher_statistics_filter_values(request.GET)
    if request.user.is_superuser:
        enrollments = CourseEnrollment.objects.filter(
            status='approved'
        ).select_related('student', 'course')
    else:
        enrollments = CourseEnrollment.objects.filter(
            status='approved',
            course__teacher=request.user,
        )

    class_names = sorted(
        {
            class_name.strip()
            for class_name in enrollments.values_list(
                'student__userprofile__class_name',
                flat=True,
            )
            if class_name and class_name.strip()
        },
        key=str.casefold,
    )
    course_options = sorted(
        set(enrollments.values_list('course_id', 'course__title')),
        key=lambda item: item[1].casefold(),
    )
    if filters['class_name']:
        enrollments = enrollments.filter(
            student__userprofile__class_name__iexact=filters['class_name'],
        )
    if filters['course_id']:
        if filters['course_id'].isdigit():
            enrollments = enrollments.filter(
                course_id=filters['course_id'],
            )
        else:
            enrollments = enrollments.none()
    if filters['club_memberships']:
        enrollments = enrollments.filter(
            student__userprofile__club_memberships__icontains=(
                filters['club_memberships']
            ),
        )
    enrollments = enrollments.select_related('student', 'course')

    rows = {}
    deadline_rows = []
    reward_rows = []
    certificate_rows = []
    for enrollment in enrollments:
        student = enrollment.student
        penalties = recompute_student_discipline_penalties(student)
        deadline_penalties = recompute_student_assignment_penalties(student)
        course_penalties = [
            penalty
            for penalty in penalties
            if penalty.lesson.course_id == enrollment.course_id
        ]
        course_deadline_penalties = [
            penalty
            for penalty in deadline_penalties
            if penalty.assignment.lesson.course_id == enrollment.course_id
        ]
        for campaign in RankingRewardCampaign.objects.filter(
            course=enrollment.course,
        ):
            process_ranking_reward_campaign(campaign)
        reward_awards = RankingRewardAward.objects.filter(
            student=student,
            campaign__course=enrollment.course,
        ).select_related('campaign').order_by('-awarded_at')
        certificate_awards = Certificate.objects.filter(
            user=student,
            course=enrollment.course,
        )
        if (
            not course_penalties
            and not course_deadline_penalties
            and not reward_awards
            and not certificate_awards
        ):
            continue
        key = (student.id, enrollment.course_id)
        rows[key] = {
            'student': student,
            'course': enrollment.course,
            'penalties': course_penalties,
            'deadline_penalties': course_deadline_penalties,
            'penalty_total': sum(
                penalty.penalty_points
                for penalty in course_penalties
            ) + sum(
                penalty.penalty_points
                for penalty in course_deadline_penalties
            ),
        }
        for penalty in course_deadline_penalties:
            deadline_rows.append({
                'student': student,
                'course': enrollment.course,
                'penalty': penalty,
            })
        for award in reward_awards:
            reward_rows.append({
                'student': student,
                'course': enrollment.course,
                'award': award,
            })
        for certificate in certificate_awards:
            certificate_rows.append({
                'student': student,
                'course': enrollment.course,
                'certificate': certificate,
            })

    return {
        'discipline_rows': [
            row for row in rows.values() if row['penalties']
        ],
        'deadline_rows': deadline_rows,
        'reward_rows': reward_rows,
        'certificate_rows': certificate_rows,
        'class_names': class_names,
        'course_options': course_options,
        'filters': filters,
    }


@teacher_required
def teacher_statistics(request):
    from django.utils import timezone
    from django.urls import reverse
    from main.models import (
        AcademicDisciplinePenalty,
        AssignmentDeadlinePenalty,
    )

    if request.method == 'POST':
        if request.POST.get('action') != 'clear_discipline':
            messages.error(request, 'Noma’lum statistika amali.')
            return redirect('teacher_statistics')

        penalties = AcademicDisciplinePenalty.objects.filter(
            is_active=True,
        )
        if not request.user.is_superuser:
            penalties = penalties.filter(
                lesson__course__teacher=request.user,
            )
        deadline_penalties = AssignmentDeadlinePenalty.objects.filter(
            is_active=True,
        )
        if not request.user.is_superuser:
            deadline_penalties = deadline_penalties.filter(
                assignment__lesson__course__teacher=request.user,
            )
        filters = _teacher_statistics_filter_values(request.POST)
        if filters['class_name']:
            penalties = penalties.filter(
                user__userprofile__class_name__iexact=filters['class_name'],
            )
            deadline_penalties = deadline_penalties.filter(
                student__userprofile__class_name__iexact=(
                    filters['class_name']
                ),
            )
        if filters['course_id']:
            if filters['course_id'].isdigit():
                penalties = penalties.filter(
                    lesson__course_id=filters['course_id'],
                )
                deadline_penalties = deadline_penalties.filter(
                    assignment__lesson__course_id=filters['course_id'],
                )
            else:
                penalties = penalties.none()
                deadline_penalties = deadline_penalties.none()
        if filters['club_memberships']:
            penalties = penalties.filter(
                user__userprofile__club_memberships__icontains=(
                    filters['club_memberships']
                ),
            )
            deadline_penalties = deadline_penalties.filter(
                student__userprofile__club_memberships__icontains=(
                    filters['club_memberships']
                ),
            )
        discipline_cleared_count = penalties.update(
            is_active=False,
            is_dismissed=True,
            updated_at=timezone.now(),
        )
        deadline_cleared_count = deadline_penalties.update(
            is_active=False,
            is_dismissed=True,
            updated_at=timezone.now(),
        )
        if discipline_cleared_count + deadline_cleared_count:
            messages.success(
                request,
                f'{discipline_cleared_count} ta akademik jazo va '
                f'{deadline_cleared_count} ta muddati o‘tgan vazifa jazosi '
                'tozalandi.',
            )
        else:
            messages.info(
                request,
                'Tozalash uchun faol akademik yoki muddati o‘tgan vazifa '
                'jazosi yo‘q.',
            )
        statistics_url = reverse('teacher_statistics')
        query = urlencode({
            key: value
            for key, value in filters.items()
            if value
        })
        if query:
            statistics_url = f'{statistics_url}?{query}'
        return redirect(statistics_url)

    return render(
        request,
        'teacher_panel/statistics.html',
        _teacher_statistics_context(request),
    )


@teacher_required
def teacher_statistics_export(request):
    context = _teacher_statistics_context(request)
    rows = [
        (
            row['student'].get_full_name() or row['student'].username,
            row['student'].username,
            row['course'].title,
            penalty.lesson.title,
            f'-{penalty.penalty_points} ball',
            penalty.reason,
            penalty.first_detected_at.strftime('%d.%m.%Y %H:%M'),
        )
        for row in context['discipline_rows']
        for penalty in row['penalties']
    ]
    headers = (
        'O‘quvchi',
        'Username',
        'Kurs',
        'Dars',
        'Ayirish',
        'Sabab',
        'Aniqlangan vaqt',
    )
    response = HttpResponse(
        build_excel_workbook(headers, rows, 'Akademik'),
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        ),
    )
    response['Content-Disposition'] = (
        'attachment; filename="akademik_masuliyatsizlik.xlsx"'
    )
    return response