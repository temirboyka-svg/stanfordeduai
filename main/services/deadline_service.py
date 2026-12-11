from django.utils import timezone
from django.utils.dateparse import parse_datetime

from main.models import (
    AssignmentDeadlinePenalty,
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
    AssignmentDeadlinePenalty.objects.filter(
        student=student,
        assignment=assignment,
        is_active=True,
    ).update(
        is_active=False,
        penalty_points=0,
        reason=(
            "Alohida muddat jarimasi bekor qilindi; "
            "dars jarimasi umumiy shartlar bilan hisoblanadi."
        ),
        updated_at=timezone.now(),
    )
    return None


def recompute_student_assignment_penalties(student):
    AssignmentDeadlinePenalty.objects.filter(
        student=student,
        is_active=True,
    ).update(
        is_active=False,
        penalty_points=0,
        reason=(
            "Alohida muddat jarimasi bekor qilindi; "
            "dars jarimasi umumiy shartlar bilan hisoblanadi."
        ),
        updated_at=timezone.now(),
    )
    return []
