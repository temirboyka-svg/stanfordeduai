from collections import defaultdict

from django.db.models import (
    Avg,
    Count,
)

from main.models import (
    Result,
    AssignmentSubmission,
    CourseEnrollment,
    UserProfile,
)


def normalize_assignment_score(submission):
    max_score = submission.assignment.score
    if max_score <= 0:
        return 0
    score = submission.score
    return round(min(max(score * 100 / max_score, 0), 100), 1)


def normalize_percentage(value):
    return min(max(float(value), 0), 100)


def average_result_percentage(results):
    scores = [
        normalize_percentage(value)
        for value in results.values_list("percentage", flat=True)
    ]
    return round(sum(scores) / len(scores), 1) if scores else 0


def average_assignment_percentage(submissions):
    best_scores = {}
    for submission in submissions:
        assignment_id = submission.assignment_id
        percentage = normalize_assignment_score(submission)
        best_scores[assignment_id] = max(
            best_scores.get(assignment_id, 0),
            percentage,
        )

    scores = list(best_scores.values())
    if not scores:
        return 0
    return round(sum(scores) / len(scores), 1)


def build_course_class_rankings(course_ids=None):
    from quiz.models import QuizAttempt

    enrollments = CourseEnrollment.objects.filter(
        status="approved",
        student__userprofile__role="student",
    ).select_related("course", "student", "student__userprofile")
    if course_ids is not None:
        enrollments = enrollments.filter(course_id__in=course_ids)

    groups = {}
    enrolled = {}
    for enrollment in enrollments:
        profile = enrollment.student.userprofile
        class_name = profile.class_name.strip()
        if not class_name:
            continue
        pair = (enrollment.student_id, enrollment.course_id)
        enrolled[pair] = enrollment
        group_key = (enrollment.course_id, class_name.casefold())
        groups.setdefault(group_key, {
            "course": enrollment.course,
            "class_name": class_name,
            "students": [],
        })

    if not enrolled:
        return []

    student_ids = enrollments.values("student_id")
    ranked_course_ids = enrollments.values("course_id")
    test_scores = defaultdict(list)
    best_quizzes = {}
    lessons_with_attempts = set()
    attempts = QuizAttempt.objects.filter(
        user_id__in=student_ids,
        quiz__lesson__course_id__in=ranked_course_ids,
        status="submitted",
    ).values_list(
        "user_id", "quiz__lesson__course_id", "quiz_id",
        "quiz__lesson_id", "percentage",
    )
    for user_id, course_id, quiz_id, lesson_id, percentage in attempts:
        pair = (user_id, course_id)
        if pair not in enrolled:
            continue
        lessons_with_attempts.add((user_id, lesson_id))
        key = (user_id, course_id, quiz_id)
        best_quizzes[key] = max(
            best_quizzes.get(key, 0), normalize_percentage(percentage)
        )
    for (user_id, course_id, _), percentage in best_quizzes.items():
        test_scores[(user_id, course_id)].append(percentage)

    legacy_results = Result.objects.filter(
        user_id__in=student_ids,
        lesson__course_id__in=ranked_course_ids,
    ).values_list("user_id", "lesson__course_id", "lesson_id", "percentage")
    for user_id, course_id, lesson_id, percentage in legacy_results:
        pair = (user_id, course_id)
        if pair in enrolled and (user_id, lesson_id) not in lessons_with_attempts:
            test_scores[pair].append(normalize_percentage(percentage))

    best_assignments = {}
    submissions = AssignmentSubmission.objects.filter(
        student_id__in=student_ids,
        assignment__lesson__course_id__in=ranked_course_ids,
        status="checked",
    ).select_related("assignment__lesson")
    for submission in submissions:
        pair = (submission.student_id, submission.assignment.lesson.course_id)
        enrollment = enrolled.get(pair)
        if enrollment is None:
            continue
        target_class = submission.assignment.target_class_name.strip()
        class_name = enrollment.student.userprofile.class_name.strip()
        if target_class and target_class.casefold() != class_name.casefold():
            continue
        key = (pair, submission.assignment_id)
        best_assignments[key] = max(
            best_assignments.get(key, 0), normalize_assignment_score(submission)
        )
    assignment_scores = defaultdict(list)
    for (pair, _), percentage in best_assignments.items():
        assignment_scores[pair].append(percentage)

    for pair, enrollment in enrolled.items():
        tests = test_scores[pair]
        assignments = assignment_scores[pair]
        if not tests and not assignments:
            continue
        test_average = round(sum(tests) / len(tests), 1) if tests else 0
        assignment_average = (
            round(sum(assignments) / len(assignments), 1) if assignments else 0
        )
        if tests and assignments:
            score = test_average * 0.6 + assignment_average * 0.4
        else:
            score = test_average if tests else assignment_average
        profile = enrollment.student.userprofile
        group_key = (enrollment.course_id, profile.class_name.strip().casefold())
        groups[group_key]["students"].append({
            "user": enrollment.student,
            "profile": profile,
            "test_avg": test_average,
            "assignment_avg": assignment_average,
            "has_tests": bool(tests),
            "has_assignments": bool(assignments),
            "score": round(score, 1),
        })

    rankings = []
    for group in groups.values():
        students = group["students"]
        students.sort(key=lambda row: (
            not (row["has_tests"] and row["has_assignments"]),
            -row["score"],
            row["user"].id,
        ))
        for rank, student in enumerate(students, start=1):
            student["rank"] = rank
        if students:
            rankings.append({**group, "students": students[:5]})
    return sorted(
        rankings,
        key=lambda group: (
            group["class_name"].casefold(),
            group["course"].title.casefold(),
            group["course"].id,
        ),
    )


def build_results_ranking():
    results = Result.objects.select_related("user", "lesson")
    submissions = AssignmentSubmission.objects.select_related(
        "student",
        "assignment",
    ).filter(status="checked")

    best_test_scores = {}
    for result in results:
        lesson_key = (
            ("lesson", result.lesson_id)
            if result.lesson_id is not None
            else ("result", result.pk)
        )
        key = (result.user_id, lesson_key)
        percentage = normalize_percentage(result.percentage)
        current = best_test_scores.get(key)
        if current is None or percentage > current[1]:
            best_test_scores[key] = (result.user, percentage)

    best_assignment_scores = {}
    for submission in submissions:
        key = (submission.student_id, submission.assignment_id)
        percentage = normalize_assignment_score(submission)
        current = best_assignment_scores.get(key)
        if current is None or percentage > current[1]:
            best_assignment_scores[key] = (submission.student, percentage)

    students = {}
    top_test_scores = {}
    student_user_ids = set(
        UserProfile.objects.filter(role="student").values_list(
            "user_id",
            flat=True,
        )
    )

    for (user_id, _), (user, percentage) in best_test_scores.items():
        student = students.setdefault(
            user_id,
            {
                "user": user,
                "test_scores": [],
                "assignment_scores": [],
            },
        )
        student["test_scores"].append(percentage)
        if user_id in student_user_ids:
            top_test_scores.setdefault(user_id, []).append(percentage)

    for (user_id, _), (user, percentage) in best_assignment_scores.items():
        student = students.setdefault(
            user_id,
            {
                "user": user,
                "test_scores": [],
                "assignment_scores": [],
            },
        )
        student["assignment_scores"].append(percentage)

    top_test_averages = sorted(
        (
            {
                "user_id": user_id,
                "avg_score": sum(scores) / len(scores),
            }
            for user_id, scores in top_test_scores.items()
        ),
        key=lambda item: (-item["avg_score"], item["user_id"]),
    )[:5]
    top_test_profiles = {
        profile.user_id: profile
        for profile in UserProfile.objects.filter(
            role="student",
            user_id__in=[item["user_id"] for item in top_test_averages],
        ).select_related("user")
    }
    top_test_students = [
        {
            "profile": top_test_profiles[item["user_id"]],
            "avg_score": round(item["avg_score"], 1),
        }
        for item in top_test_averages
        if item["user_id"] in top_test_profiles
    ]

    ranking = []

    for student in students.values():

        test_avg = 0
        assignment_avg = 0

        if student["test_scores"]:

            test_avg = sum(
                student["test_scores"]
            ) / len(
                student["test_scores"]
            )

        if student["assignment_scores"]:

            assignment_avg = sum(
                student["assignment_scores"]
            ) / len(
                student["assignment_scores"]
            )

        overall = (

            test_avg * 0.6

            +

            assignment_avg * 0.4

        )

        ranking.append({

            "user": student["user"],

            "test_avg": round(test_avg, 1),

            "assignment_avg": round(assignment_avg, 1),

            "overall": round(overall, 1)

        })

    ranking.sort(
        key=lambda item: (
            -item["overall"],
            item["user"].username.casefold(),
        )
    )

    ranked_user_ids = [item["user"].id for item in ranking]
    student_profiles = {
        profile.user_id: profile
        for profile in UserProfile.objects.filter(
            role="student",
            user_id__in=ranked_user_ids,
        )
    }
    students_by_class = {}
    it_top_students = []
    it_club_top_students = []

    for student in ranking:
        profile = student_profiles.get(student["user"].id)
        if not profile:
            continue

        class_name = profile.class_name.strip()
        ranked_student = {
            **student,
            "class_name": class_name,
        }

        club_names = {
            club.strip().casefold()
            for club in (profile.club_memberships or "").split(",")
            if club.strip()
        }
        if any(
            club == "it" or club.startswith("it ")
            for club in club_names
        ):
            it_club_top_students.append(ranked_student)

        if not class_name:
            continue

        class_key = class_name.casefold()
        class_group = students_by_class.setdefault(
            class_key,
            {
                "class_name": class_name,
                "students": [],
            },
        )
        class_group["students"].append(ranked_student)

        if "it" in class_name.casefold():
            it_top_students.append(ranked_student)

    class_top_students = [
        {
            **group,
            "students": group["students"][:5],
        }
        for group in sorted(
            students_by_class.values(),
            key=lambda item: item["class_name"].casefold(),
        )
    ]

    certificate_candidates = [

        x

        for x in ranking

        if x["overall"] >= 80

    ]

    top_students = ranking[:10]

    avg_percentage = 0

    if ranking:

        avg_percentage = round(

            sum(

                x["overall"]

                for x in ranking

            ) / len(ranking),

            1

        )

    return {

        "ranking": ranking,

        "top_students": top_students,
        "top_test_students": top_test_students,
        "class_top_students": class_top_students,
        "course_rankings": build_course_class_rankings(),
        "it_top_students": it_top_students[:5],
        "it_club_top_students": it_club_top_students[:5],
        "avg_percentage": avg_percentage,

        "certificate_candidates": certificate_candidates,

    }






from django.db.models import Avg, Count

from main.models import (
    MentorStudent,
    AssignmentSubmission,
    LessonQuestion,
)


def mentor_dashboard_statistics(mentor):

    student_ids = MentorStudent.objects.filter(
        mentor=mentor
    ).values_list(
        "student_id",
        flat=True
    )

    students_count = len(student_ids)

    assignments_count = AssignmentSubmission.objects.filter(
        student_id__in=student_ids
    ).count()

    questions_count = LessonQuestion.objects.filter(
        user_id__in=student_ids
    ).count()

    avg_score = AssignmentSubmission.objects.filter(
        student_id__in=student_ids
    ).aggregate(
        Avg("score")
    )["score__avg"] or 0

    assigned_student_ids = set(student_ids)
    course_ids = CourseEnrollment.objects.filter(
        student_id__in=student_ids,
        status="approved",
    ).values_list("course_id", flat=True)
    course_rankings = []
    for group in build_course_class_rankings(course_ids):
        students = [
            row for row in group["students"]
            if row["user"].id in assigned_student_ids
        ]
        if students:
            course_rankings.append({**group, "students": students})

    return {

        "students_count": students_count,

        "assignments_count": assignments_count,

        "questions_count": questions_count,

        "avg_score": round(avg_score, 1),

        "course_rankings": course_rankings,

    }




from main.models import (
    Course,
    Lesson,
    Assignment,
)

from quiz.models import (
    Quiz,
)


def teacher_dashboard_statistics(teacher):

    courses_count = Course.objects.filter(
        teacher=teacher
    ).count()

    lessons_count = Lesson.objects.filter(
        course__teacher=teacher
    ).count()

    tests_count = Quiz.objects.filter(
        lesson__course__teacher=teacher
    ).count()

    assignments_count = Assignment.objects.filter(
        lesson__course__teacher=teacher
    ).count()

    return {

        "courses_count": courses_count,

        "lessons_count": lessons_count,

        "tests_count": tests_count,

        "assignments_count": assignments_count,
        "course_rankings": build_course_class_rankings(
            Course.objects.filter(teacher=teacher).values_list("id", flat=True)
        ),

    }





from main.models import (
    Assignment,
    AssignmentSubmission,
    Certificate,
)


def student_dashboard_statistics(student):
    courses_count = CourseEnrollment.objects.filter(
        student=student,
        status="approved"
    ).count()

    eligible_assignments = Assignment.objects.filter(
        lesson__course__courseenrollment__student=student,
        lesson__course__courseenrollment__status="approved"
    ).distinct().count()

    submitted_assignments = AssignmentSubmission.objects.filter(
        student=student,
        assignment__lesson__course__courseenrollment__student=student,
        assignment__lesson__course__courseenrollment__status="approved",
    ).values(
        "assignment_id"
    ).distinct().count()

    certificates_count = Certificate.objects.filter(
        user=student
    ).count()

    completed_percent = 0

    total_assignments = eligible_assignments
    if total_assignments:
        completed_percent = min(
            100,
            round(submitted_assignments * 100 / total_assignments, 1),
        )

    approved_enrollments = CourseEnrollment.objects.filter(
        student=student,
        status="approved",
    ).select_related("course")

    student_profile = getattr(student, "userprofile", None)
    class_name = (
        student_profile.class_name.strip()
        if student_profile
        else ""
    )

    course_rankings = [
        group for group in build_course_class_rankings(
            approved_enrollments.values_list("course_id", flat=True)
        )
        if group["class_name"].casefold() == class_name.casefold()
    ] if class_name else []

    return {

        "courses_count": courses_count,

        "total_assignments": total_assignments,

        "submitted_assignments": submitted_assignments,

        "certificates_count": certificates_count,

        "completed_percent": completed_percent,
        "course_rankings": course_rankings,

    }