from django.utils import timezone

from quiz.models import QuizAttempt

from main.models import (
    AcademicDisciplinePenalty,
    AssignmentSubmission,
)
from main.services.lesson_progression import get_lesson_assignments


def get_lesson_discipline_status(user, lesson):
    quizzes = list(lesson.quizzes.filter(is_active=True))
    passed_quiz_count = 0
    quiz_results = []

    for quiz in quizzes:
        attempt = (
            QuizAttempt.objects.filter(
                user=user,
                quiz=quiz,
                status="submitted",
            )
            .order_by("-percentage")
            .first()
        )
        percentage = attempt.percentage if attempt else 0
        is_passing = percentage >= 50
        if is_passing:
            passed_quiz_count += 1
        quiz_results.append({
            "title": quiz.title,
            "percentage": round(percentage, 1),
            "passed": is_passing,
        })

    required_quiz_count = (
        (len(quizzes) + 1) // 2
        if quizzes
        else 0
    )
    quiz_requirement_met = (
        not quizzes
        or passed_quiz_count >= required_quiz_count
    )

    assignments = list(
        get_lesson_assignments(lesson, user)
    )
    checked_assignment_ids = set(
        AssignmentSubmission.objects.filter(
            assignment__in=assignments,
            student=user,
            status="checked",
        ).values_list("assignment_id", flat=True)
    )
    solved_assignment_count = len(checked_assignment_ids)
    required_assignment_count = min(2, len(assignments))
    assignment_requirement_met = (
        not assignments
        or solved_assignment_count >= required_assignment_count
    )

    now = timezone.now()
    due_schedule_assignments = [
        assignment
        for assignment in assignments
        if (
            assignment.schedule_id
            and assignment.deadline
            and assignment.deadline <= now
        )
    ]
    missed_deadline_assignments = [
        assignment
        for assignment in due_schedule_assignments
        if not AssignmentSubmission.objects.filter(
            assignment=assignment,
            student=user,
            created_at__lte=assignment.deadline,
        ).exists()
    ]
    deadline_requirement_met = not missed_deadline_assignments

    failed_reasons = []
    if missed_deadline_assignments:
        missed_titles = ", ".join(
            assignment.title
            for assignment in missed_deadline_assignments
        )
        failed_reasons.append(
            f"Jadval muddatida bajarilmagan vazifalar: {missed_titles}"
        )
    if quizzes and not quiz_requirement_met:
        failed_reasons.append(
            "Testlarning 50% mezoni bajarilmadi"
        )
    if assignments and not assignment_requirement_met:
        failed_reasons.append(
            f"Kamida {required_assignment_count} ta masala ishlanmadi"
        )

    penalty_applied = (
        bool(due_schedule_assignments)
        and bool(quizzes)
        and bool(assignments)
        and not deadline_requirement_met
        and not quiz_requirement_met
        and not assignment_requirement_met
    )
    penalty_points = 3 if penalty_applied else 0
    reason = "; ".join(failed_reasons)
    if penalty_points:
        reason += f". Jami -{penalty_points} ball."
    return {
        "penalty_applied": penalty_applied,
        "penalty_points": penalty_points,
        "reason": reason,
        "quiz_count": len(quizzes),
        "passed_quiz_count": passed_quiz_count,
        "required_quiz_count": required_quiz_count,
        "assignment_count": len(assignments),
        "solved_assignment_count": solved_assignment_count,
        "required_assignment_count": required_assignment_count,
        "due_schedule_assignment_count": len(due_schedule_assignments),
        "missed_deadline_count": len(missed_deadline_assignments),
        "deadline_requirement_met": deadline_requirement_met,
        "quiz_results": quiz_results,
    }


def recompute_lesson_discipline_penalty(user, lesson):
    status = get_lesson_discipline_status(user, lesson)
    penalty, created = AcademicDisciplinePenalty.objects.get_or_create(
        user=user,
        lesson=lesson,
        defaults={
            "penalty_points": status["penalty_points"],
            "reason": status["reason"],
            "is_active": status["penalty_applied"],
        },
    )
    if not created:
        if penalty.is_dismissed and status["penalty_applied"]:
            return None

        changes = {}
        if penalty.is_dismissed:
            penalty.is_dismissed = False
            changes["is_dismissed"] = True
        if penalty.is_active != status["penalty_applied"]:
            penalty.is_active = status["penalty_applied"]
            changes["is_active"] = True
        if penalty.penalty_points != status["penalty_points"]:
            penalty.penalty_points = status["penalty_points"]
            changes["penalty_points"] = True
        if penalty.reason != status["reason"]:
            penalty.reason = status["reason"]
            changes["reason"] = True
        if changes:
            penalty.save(update_fields=[*changes])
    return penalty if status["penalty_applied"] else None


def recompute_student_discipline_penalties(user):
    from main.models import Lesson

    active_penalties = []
    lessons = Lesson.objects.filter(
        course__courseenrollment__student=user,
        course__courseenrollment__status='approved',
    ).distinct()
    for lesson in lessons:
        penalty = recompute_lesson_discipline_penalty(user, lesson)
        if penalty:
            active_penalties.append(penalty)
    return active_penalties
