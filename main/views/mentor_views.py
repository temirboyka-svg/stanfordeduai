from .common import *
from django.db import transaction
from django.views.decorators.http import require_POST
from main.permissions import superuser_required, mentor_required, mentor_or_superuser_required
from main.services.statistics_service import mentor_dashboard_statistics
from main.telegram_utils import send_telegram_message_to_user
from main.models import (
    MentorStudent,
    RankingRewardAward,
    RankingRewardCampaign,
    TeacherManualPenalty,
    TeacherRecognitionReward,
)


@mentor_required
def mentor_dashboard(request):
    context = mentor_dashboard_statistics(request.user)
    return render(request, "mentor_panel/mentor_dashboard.html", context)


@mentor_required
def mentor_reward_approvals(request):
    assigned_student_ids = MentorStudent.objects.filter(
        mentor=request.user,
    ).values_list('student_id', flat=True)
    pending_rewards = TeacherRecognitionReward.objects.filter(
        student_id__in=assigned_student_ids,
        status='pending',
    ).select_related(
        'teacher',
        'student',
    )
    approved_rewards = TeacherRecognitionReward.objects.filter(
        student_id__in=assigned_student_ids,
        status='approved',
        approved_by=request.user,
    ).select_related(
        'teacher',
        'student',
    )[:50]
    return render(
        request,
        'mentor_panel/reward_approvals.html',
        {
            'pending_rewards': pending_rewards,
            'approved_rewards': approved_rewards,
        },
    )


@mentor_required
@require_POST
def approve_teacher_reward(request, reward_id):
    assigned_student_ids = MentorStudent.objects.filter(
        mentor=request.user,
    ).values_list('student_id', flat=True)
    with transaction.atomic():
        reward = get_object_or_404(
            TeacherRecognitionReward.objects.select_for_update().filter(
                student_id__in=assigned_student_ids,
            ),
            pk=reward_id,
        )
        if reward.status != 'pending':
            messages.info(request, 'Bu rag‘bat avval tasdiqlangan.')
        else:
            reward.status = 'approved'
            reward.approved_by = request.user
            reward.approved_at = timezone.now()
            reward.save(
                update_fields=[
                    'status',
                    'approved_by',
                    'approved_at',
                ],
            )
            messages.success(
                request,
                'Rag‘bat tasdiqlandi va o‘quvchining balliga qo‘shildi.',
            )
    return redirect('mentor_reward_approvals')


@mentor_required
def mentor_penalty_approvals(request):
    assigned_student_ids = MentorStudent.objects.filter(
        mentor=request.user,
    ).values_list('student_id', flat=True)
    pending_penalties = TeacherManualPenalty.objects.filter(
        student_id__in=assigned_student_ids,
        status='pending',
    ).select_related(
        'teacher',
        'student',
    )
    approved_penalties = TeacherManualPenalty.objects.filter(
        student_id__in=assigned_student_ids,
        status='approved',
        approved_by=request.user,
    ).select_related(
        'teacher',
        'student',
    )[:50]
    return render(
        request,
        'mentor_panel/penalty_approvals.html',
        {
            'pending_penalties': pending_penalties,
            'approved_penalties': approved_penalties,
        },
    )


@mentor_required
@require_POST
def approve_teacher_penalty(request, penalty_id):
    assigned_student_ids = MentorStudent.objects.filter(
        mentor=request.user,
    ).values_list('student_id', flat=True)
    with transaction.atomic():
        penalty = get_object_or_404(
            TeacherManualPenalty.objects.select_for_update().filter(
                student_id__in=assigned_student_ids,
            ),
            pk=penalty_id,
        )
        if penalty.status != 'pending':
            messages.info(request, 'Bu jarima avval tasdiqlangan.')
        else:
            penalty.status = 'approved'
            penalty.approved_by = request.user
            penalty.approved_at = timezone.now()
            penalty.save(
                update_fields=[
                    'status',
                    'approved_by',
                    'approved_at',
                ],
            )
            messages.success(
                request,
                'Jarima tasdiqlandi va o‘quvchi hisobiga qo‘shildi.',
            )
    return redirect('mentor_penalty_approvals')


@superuser_required
def mentor_students(request):

    mentors = UserProfile.objects.filter(
        role='mentor'
    ).select_related('user')

    students = UserProfile.objects.filter(
        role='student'
    ).select_related('user')
    student_classes = list(
        students.exclude(class_name='')
        .values_list('class_name', flat=True)
        .distinct()
        .order_by('class_name')
    )

    if request.method == 'POST':

        mentor_id = request.POST.get('mentor')
        selected_students = request.POST.getlist('students')

        mentor_user = get_object_or_404(User, id=mentor_id)

        MentorStudent.objects.filter(
            mentor=mentor_user
        ).delete()

        for student_id in selected_students:
            student_user = get_object_or_404(User, id=student_id)
            MentorStudent.objects.create(
                mentor=mentor_user,
                student=student_user
            )

        return redirect('mentor_students')

    relations = MentorStudent.objects.select_related(
        'mentor',
        'student'
    )

    return render(
        request,
        'admin_panel/mentor_students.html',
        {
            'mentors': mentors,
            'students': students,
            'student_classes': student_classes,
            'relations': relations
        }
    )


@mentor_required
def my_students(request):

    students = MentorStudent.objects.filter(
        mentor=request.user
    ).select_related('student')

    return render(
        request,
        'mentor_panel/my_students.html',
        {'students': students}
    )


@mentor_or_superuser_required
def student_profile(request, user_id):

    student = get_object_or_404(User, id=user_id)

    if not request.user.is_superuser:
        is_assigned = MentorStudent.objects.filter(
            mentor=request.user,
            student=student
        ).exists()
        if not is_assigned:
            return redirect('my_students')

    assignments = AssignmentSubmission.objects.filter(
        student=student
    )

    questions = LessonQuestion.objects.filter(
        user=student
    )

    avg_score = AssignmentSubmission.objects.filter(
        student=student
    ).aggregate(
        Avg('score')
    )['score__avg'] or 0

    student_rank = AssignmentSubmission.objects.filter(
        student=student
    ).count()
    from main.services.discipline_service import recompute_student_discipline_penalties
    discipline_penalties = recompute_student_discipline_penalties(student)
    from main.services.deadline_service import recompute_student_assignment_penalties
    deadline_penalties = recompute_student_assignment_penalties(student)
    penalty_total = sum(
        penalty.penalty_points
        for penalty in discipline_penalties
    )
    deadline_penalty_total = sum(
        penalty.penalty_points
        for penalty in deadline_penalties
    )
    discipline_penalty_total = sum(
        penalty.penalty_points
        for penalty in discipline_penalties
    )
    from main.services.ranking_reward_service import process_ranking_reward_campaign
    for campaign in RankingRewardCampaign.objects.filter(
        course__courseenrollment__student=student,
        course__courseenrollment__status='approved',
    ).distinct():
        process_ranking_reward_campaign(campaign)
    reward_awards = RankingRewardAward.objects.filter(
        student=student,
    ).select_related(
        'campaign',
        'campaign__course',
    ).order_by('-awarded_at')
    manual_penalties = TeacherManualPenalty.objects.filter(
        student=student,
    ).select_related(
        'teacher',
        'approved_by',
    )
    manual_penalty_total = sum(
        penalty.penalty_points
        for penalty in manual_penalties
        if penalty.status == 'approved'
    )
    certificate_awards = Certificate.objects.filter(
        user=student,
    ).select_related('course').order_by('-issued_at')

    return render(
        request,
        'mentor_panel/student_profile.html',
        {
            'student': student,
            'assignments': assignments,
            'questions': questions,
            'avg_score': round(avg_score, 1),
            'student_rank': student_rank,
            'discipline_penalties': discipline_penalties,
            'deadline_penalties': deadline_penalties,
            'discipline_penalty_total': discipline_penalty_total,
            'deadline_penalty_total': deadline_penalty_total,
            'reward_awards': reward_awards,
            'manual_penalties': manual_penalties,
            'manual_penalty_total': manual_penalty_total,
            'certificate_awards': certificate_awards,
        }
    )


@mentor_or_superuser_required
def mentor_questions(request):

    questions_qs = LessonQuestion.objects.select_related(
        'user',
        'lesson'
    )

    if not request.user.is_superuser:
        student_ids = MentorStudent.objects.filter(
            mentor=request.user
        ).values_list('student_id', flat=True)
        questions_qs = questions_qs.filter(user_id__in=student_ids)

    questions = questions_qs.order_by('-created_at')

    return render(
        request,
        'mentor_panel/questions.html',
        {'questions': questions}
    )


@mentor_or_superuser_required
def answer_question(request, id):

    question = get_object_or_404(LessonQuestion, id=id)

    if not request.user.is_superuser:
        is_assigned = MentorStudent.objects.filter(
            mentor=request.user,
            student=question.user
        ).exists()
        if not is_assigned:
            return redirect('mentor_questions')

    if request.method == 'POST':

        answer = request.POST.get('answer')
        attachment = request.FILES.get('attachment')

        LessonAnswer.objects.create(
            question=question,
            mentor=request.user,
            answer=answer,
            attachment=attachment
        )

        question.status = 'answered'
        question.save()

        return redirect('mentor_questions')

    return render(
        request,
        'mentor_panel/answer_question.html',
        {'question': question}
    )


@mentor_or_superuser_required
def add_answer(request, question_id):

    question = get_object_or_404(LessonQuestion, id=question_id)

    if request.method == 'POST':

        answer_text = request.POST.get('answer')
        reply_to = request.POST.get('reply_to')
        attachment = request.FILES.get("attachment")

        LessonAnswer.objects.create(
            question=question,
            mentor=request.user,
            answer=answer_text,
            attachment=attachment,
            reply_to_id=reply_to if reply_to else None
        )

        profile = UserProfile.objects.filter(user=question.user).first()
        if profile and profile.telegram_chat_id:
            send_telegram_message_to_user(
                profile.telegram_chat_id,
                f"📩 Sizning savolingizga mentor javob berdi!\n\n"
                f"👨‍🏫 Mentor: {request.user.username}\n\n"
                f"{answer_text}"
            )

        question.status = 'answered'
        question.save()

    return redirect(f'/lesson/{question.lesson.id}/')


@mentor_or_superuser_required
def mentor_notifications(request):

    notifications = list(
        MentorNotification.objects.filter(
            is_read=False
        ).order_by('-created_at')
    )

    MentorNotification.objects.filter(
        is_read=False
    ).update(is_read=True)

    return render(
        request,
        'notifications/mentor_notifications.html',
        {'notifications': notifications}
    )


@login_required
def my_notifications(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    role = 'admin' if request.user.is_superuser else profile.role

    if role in ('admin', 'teacher', 'mentor'):
        MentorNotification.objects.filter(is_read=False).update(is_read=True)

        if role == 'admin':
            return redirect('questions_list')
        if role == 'teacher':
            return redirect('teacher_questions')
        return redirect('mentor_questions')

    latest_answer = LessonAnswer.objects.filter(
        question__user=request.user,
        is_read=False,
    ).select_related('question__lesson').order_by('-created_at').first()

    LessonAnswer.objects.filter(
        question__user=request.user,
        is_read=False,
    ).update(is_read=True)

    if latest_answer:
        return redirect(
            f"/lesson/{latest_answer.question.lesson_id}/#questions"
        )

    return redirect('student_dashboard')
