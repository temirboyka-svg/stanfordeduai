from django.utils import timezone
from django.utils.dateparse import parse_datetime

from main.models import (
    Assignment,
    AssignmentDeadlinePenalty,
    AssignmentSubmission,
)


def parse_assignment_datetime(value):
    if not value:
        return None
    parsed = parse_datetime(str(value).strip())
    if parsed is None:
        return None
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(
            parsed,
            timezone.get_current_timezone(),
        )
    return parsed


def student_matches_assignment(student, assignment):
    if not assignment.target_class_name:
        return True
    profile = getattr(student, "userprofile", None)
    if profile is None:
        return False
    return (
        profile.class_name.strip().lower()
        == assignment.target_class_name.strip().lower()
    )


def recompute_assignment_deadline_penalty(student, assignment):
    if not student_matches_assignment(student, assignment):
        return None
    if not assignment.deadline or timezone.now() < assignment.deadline:
        return None

    submission = (
        AssignmentSubmission.objects.filter(
            assignment=assignment,
            student=student,
        )
        .order_by("created_at")
        .first()
    )
    submitted_on_time = bool(
        submission
        and submission.created_at <= assignment.deadline
    )

    penalty, created = (
        AssignmentDeadlinePenalty.objects.get_or_create(
            student=student,
            assignment=assignment,
            defaults={
                "penalty_points": 3,
                "reason": (
                    f"Vazifa {assignment.deadline:%d.%m.%Y %H:%M} muddatida "
                    "bajarilmadi."
                ),
                "is_active": not submitted_on_time,
            },
        )
    )
    if submitted_on_time:
        reason = ""
    else:
        reason = (
            f"Vazifa {assignment.deadline:%d.%m.%Y %H:%M} muddatida "
            "bajarilmadi."
        )

    if penalty.is_dismissed and not submitted_on_time:
        return None

    changes = []
    if penalty.is_dismissed:
        penalty.is_dismissed = False
        changes.append("is_dismissed")
    if (
        penalty.penalty_points != 3
        or penalty.reason != reason
        or penalty.is_active != (not submitted_on_time)
    ):
        penalty.penalty_points = 3
        penalty.reason = reason
        penalty.is_active = not submitted_on_time
        changes.extend([
            "penalty_points",
            "reason",
            "is_active",
        ])
    if changes:
        penalty.save(update_fields=[*changes, "updated_at"])

    return penalty if penalty.is_active else None


def recompute_student_assignment_penalties(student):
    penalties = []
    assignments = Assignment.objects.filter(
        lesson__course__courseenrollment__student=student,
        lesson__course__courseenrollment__status="approved",
        deadline__isnull=False,
    ).distinct()
    for assignment in assignments:
        penalty = recompute_assignment_deadline_penalty(
            student,
            assignment,
        )
        if penalty:
            penalties.append(penalty)
    return penalties
