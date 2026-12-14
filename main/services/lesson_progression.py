from django.db.models import Q
from django.utils import timezone

from main.constants import MAX_STUDENT_ASSIGNMENTS_PER_LESSON
from main.models import Assignment, AssignmentSubmission, Lesson
from main.permissions import is_admin, is_student, is_teacher
from quiz.models import Quiz, QuizAttempt


MIN_QUIZ_UNLOCK_PERCENTAGE = 60


def get_lesson_assignments(lesson, user):
    assignments = Assignment.objects.filter(lesson=lesson)

    if user.is_superuser or is_admin(user) or is_teacher(user):
        return assignments

    profile = getattr(user, "userprofile", None)
    class_name = (
        profile.class_name.strip()
        if profile and profile.class_name
        else ""
    )
    return assignments.filter(
        Q(target_class_name="")
        | Q(target_class_name__iexact=class_name),
        Q(available_at__isnull=True)
        | Q(available_at__lte=timezone.now()),
    ).order_by("id")[:MAX_STUDENT_ASSIGNMENTS_PER_LESSON]


def is_lesson_mastered(user, lesson):
    if not is_student(user):
        return True

    quiz = Quiz.objects.filter(
        lesson=lesson,
        is_active=True,
    ).first()
    if quiz and not QuizAttempt.objects.filter(
        user=user,
        quiz=quiz,
        status="submitted",
        is_passed=True,
        percentage__gte=max(
            MIN_QUIZ_UNLOCK_PERCENTAGE,
            quiz.passing_score,
        ),
    ).exists():
        return False

    assignments = get_lesson_assignments(lesson, user)
    assignment_count = assignments.count()
    if assignment_count:
        submitted_count = AssignmentSubmission.objects.filter(
            student=user,
            assignment__in=assignments,
        ).values("assignment_id").distinct().count()
        if submitted_count < (assignment_count + 1) // 2:
            return False

    return True


def get_unlocked_lesson_ids(user, lessons):
    unlocked_ids = set()
    can_unlock_next = True

    for lesson in lessons:
        if not can_unlock_next:
            break
        unlocked_ids.add(lesson.id)
        can_unlock_next = is_lesson_mastered(user, lesson)

    return unlocked_ids


def can_access_lesson_by_progress(user, lesson):
    if not is_student(user):
        return True

    previous_lessons = Lesson.objects.filter(
        course=lesson.course,
    ).filter(
        Q(order__lt=lesson.order)
        | Q(order=lesson.order, id__lt=lesson.id)
    ).order_by("order", "id")

    return all(
        is_lesson_mastered(user, previous_lesson)
        for previous_lesson in previous_lessons
    )
