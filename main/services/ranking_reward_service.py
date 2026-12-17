from django.db import transaction
from django.db.models import Max
from django.db.models import Q
from django.utils import timezone

from main.models import (
    AssignmentSubmission,
    CourseEnrollment,
    RankingRewardAward,
    RankingRewardCampaign,
)
from main.services.statistics_service import average_assignment_percentage
from quiz.models import QuizAttempt


def normalize_submission_percentage(submission):
    max_score = submission.assignment.score
    if max_score <= 0:
        return 0
    return round(
        min(max(submission.score * 100 / max_score, 0), 100),
        2,
    )


def calculate_course_ranking(campaign):
    enrollments = CourseEnrollment.objects.filter(
        course=campaign.course,
        status='approved',
        student__userprofile__class_name__iexact=campaign.target_class_name,
    ).select_related(
        'student',
        'student__userprofile',
    )

    ranking = []
    for enrollment in enrollments:
        student = enrollment.student

        submissions = AssignmentSubmission.objects.filter(
            student=student,
            assignment__lesson__course=campaign.course,
        ).filter(
            Q(assignment__target_class_name='')
            | Q(
                assignment__target_class_name__iexact=(
                    campaign.target_class_name
                )
            )
        ).filter(
            status='checked',
            created_at__gte=campaign.start_at,
            created_at__lte=campaign.end_at,
        ).select_related('assignment')
        assignment_average = average_assignment_percentage(submissions)

        quiz_percentages = [
            min(max(float(percentage), 0), 100)
            for percentage in QuizAttempt.objects.filter(
                user=student,
                quiz__lesson__course=campaign.course,
                status='submitted',
                finished_at__gte=campaign.start_at,
                finished_at__lte=campaign.end_at,
            ).values('quiz_id').annotate(
                best_percentage=Max('percentage'),
            ).values_list('best_percentage', flat=True)
        ]
        has_assignments = submissions.exists()
        test_average = (
            sum(float(percentage) for percentage in quiz_percentages)
            / len(quiz_percentages)
            if quiz_percentages
            else 0
        )

        if quiz_percentages and has_assignments:
            score = test_average * 0.6 + assignment_average * 0.4
        elif quiz_percentages:
            score = test_average
        elif has_assignments:
            score = assignment_average
        else:
            continue

        ranking.append({
            'student': student,
            'score': round(score, 2),
        })

    ranking.sort(
        key=lambda row: (-row['score'], row['student'].id),
    )
    for index, row in enumerate(ranking[:5], start=1):
        row['rank'] = index
    return ranking[:5]


@transaction.atomic
def process_ranking_reward_campaign(campaign):
    campaign = RankingRewardCampaign.objects.select_for_update().get(
        pk=campaign.pk,
    )
    now = timezone.now()
    if campaign.status == 'scheduled' and now >= campaign.start_at:
        campaign.status = 'active'
        campaign.save(update_fields=['status'])

    if campaign.status in {'active', 'scheduled'} and now >= campaign.end_at:
        campaign.status = 'completed'
        campaign.completed_at = now
        campaign.save(update_fields=['status', 'completed_at'])

    if campaign.status != 'completed':
        return calculate_course_ranking(campaign)

    ranking = calculate_course_ranking(campaign)
    for row in ranking:
        RankingRewardAward.objects.get_or_create(
            campaign=campaign,
            student=row['student'],
            defaults={
                'rank': row['rank'],
                'score': row['score'],
                'reward_points': 2,
                'reason': (
                    f"{campaign.target_class_name} sinfi, "
                    f"{campaign.course.title} kursi bo‘yicha "
                    f"TOP {row['rank']} natija — tanlangan davrda "
                    f"test va vazifalar natijalari uchun "
                    f"+2 ball."
                ),
            },
        )
    return ranking
