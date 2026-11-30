from django.db.models import Avg

from quiz.models import QuizAttempt

from main.models import (
    Assignment,
    AssignmentSubmission,
    CourseEnrollment,
    Lesson,
    LessonProgress,
)


def normalize_assignment_score(submission):
    max_score = submission.assignment.score
    if max_score <= 0:
        return 0
    return round(
        min(max(submission.score * 100 / max_score, 0), 100),
        2,
    )


def get_course_certificate_status(user, course):
    enrollment = CourseEnrollment.objects.filter(
        student=user,
        course=course,
        status="approved",
    ).first()

    lessons = Lesson.objects.filter(course=course)
    lesson_ids = list(lessons.values_list("id", flat=True))

    completed_lesson_count = LessonProgress.objects.filter(
        user=user,
        lesson_id__in=lesson_ids,
        completed=True,
    ).count()

    active_quizzes = []
    quiz_attempt_percentages = []
    quizzes_passed = True
    for lesson in lessons:
        for quiz in lesson.quizzes.filter(is_active=True):
            active_quizzes.append(quiz)
            passed_attempt = (
                QuizAttempt.objects.filter(
                    user=user,
                    quiz=quiz,
                    status="submitted",
                    is_passed=True,
                )
                .order_by("-percentage")
                .first()
            )
            if passed_attempt:
                quiz_attempt_percentages.append(passed_attempt.percentage)
            else:
                quizzes_passed = False

    assignments = Assignment.objects.filter(lesson_id__in=lesson_ids)
    assignment_submissions = AssignmentSubmission.objects.filter(
        assignment__in=assignments,
        student=user,
        status="checked",
    ).select_related("assignment")
    checked_assignment_ids = set(
        assignment_submissions.values_list(
            "assignment_id",
            flat=True,
        )
    )
    assignments_completed = all(
        assignment.id in checked_assignment_ids
        for assignment in assignments
    )

    test_average = (
        round(sum(quiz_attempt_percentages) / len(quiz_attempt_percentages), 2)
        if quiz_attempt_percentages
        else 0
    )
    assignment_percentages = [
        normalize_assignment_score(submission)
        for submission in assignment_submissions
    ]
    assignment_average = (
        round(sum(assignment_percentages) / len(assignment_percentages), 2)
        if assignment_percentages
        else 0
    )

    if quiz_attempt_percentages and assignment_percentages:
        score = round(test_average * 0.6 + assignment_average * 0.4, 2)
    elif quiz_attempt_percentages:
        score = round(test_average, 2)
    elif assignment_percentages:
        score = round(assignment_average, 2)
    else:
        score = 0

    has_lessons = bool(lesson_ids)
    lessons_completed = (
        has_lessons
        and completed_lesson_count >= len(lesson_ids)
    )
    eligible = bool(
        enrollment
        and has_lessons
        and lessons_completed
        and quizzes_passed
        and assignments_completed
        and score >= 80
    )

    return {
        "eligible": eligible,
        "enrollment": enrollment,
        "lesson_count": len(lesson_ids),
        "completed_lesson_count": completed_lesson_count,
        "quiz_count": len(active_quizzes),
        "passed_quiz_count": len(quiz_attempt_percentages),
        "assignment_count": assignments.count(),
        "checked_assignment_count": len(checked_assignment_ids),
        "test_average": test_average,
        "assignment_average": assignment_average,
        "score": score,
    }
