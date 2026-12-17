from django.db.models import (
    Avg,
    Count,
    Max,
)

from main.models import (
    Result,
    AssignmentSubmission,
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

    top_students = (
        AssignmentSubmission.objects
        .filter(
            student_id__in=student_ids
        )
        .values(
            "student__username",
            "student__first_name",
            "student__last_name",
        )
        .annotate(
            total_score=Count("id")
        )
        .order_by(
            "-total_score"
        )[:5]
    )

    return {

        "students_count": students_count,

        "assignments_count": assignments_count,

        "questions_count": questions_count,

        "avg_score": round(avg_score, 1),

        "top_students": top_students,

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

    }





from main.models import (
    CourseEnrollment,
    Assignment,
    AssignmentSubmission,
    Certificate,
)


def student_dashboard_statistics(student):
    from quiz.models import QuizAttempt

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

    course_rankings = []
    student_profile = getattr(student, "userprofile", None)
    class_name = (
        student_profile.class_name.strip()
        if student_profile
        else ""
    )

    for enrollment in approved_enrollments:
        if not class_name:
            continue

        course = enrollment.course
        enrolled_students = CourseEnrollment.objects.filter(
            course=course,
            status="approved",
            student__userprofile__role="student",
            student__userprofile__class_name__iexact=class_name,
        ).select_related(
            "student",
            "student__userprofile",
        )

        ranking = []
        for course_enrollment in enrolled_students:
            course_student = course_enrollment.student

            quiz_percentages = [
                normalize_percentage(percentage)
                for percentage in QuizAttempt.objects.filter(
                    user=course_student,
                    quiz__lesson__course=course,
                    status="submitted",
                ).values("quiz_id").annotate(
                    best_percentage=Max("percentage"),
                ).values_list("best_percentage", flat=True)
            ]
            test_average = (
                round(
                    sum(float(value) for value in quiz_percentages)
                    / len(quiz_percentages),
                    1,
                )
                if quiz_percentages
                else 0
            )

            checked_submissions = AssignmentSubmission.objects.filter(
                student=course_student,
                assignment__lesson__course=course,
                status="checked",
            ).select_related("assignment")
            assignment_average = average_assignment_percentage(
                checked_submissions
            )

            if quiz_percentages and checked_submissions:
                overall = test_average * 0.6 + assignment_average * 0.4
            elif quiz_percentages:
                overall = test_average
            elif checked_submissions:
                overall = assignment_average
            else:
                continue

            profile = getattr(course_student, "userprofile", None)
            ranking.append({
                "rank": 0,
                "user": course_student,
                "profile": profile,
                "score": round(overall, 1),
            })

        ranking.sort(
            key=lambda row: (
                -row["score"],
                row["user"].id,
            )
        )
        for rank, row in enumerate(ranking[:5], start=1):
            row["rank"] = rank

        if ranking:
            course_rankings.append({
                "course": course,
                "class_name": class_name,
                "students": ranking[:5],
            })

    return {

        "courses_count": courses_count,

        "total_assignments": total_assignments,

        "submitted_assignments": submitted_assignments,

        "certificates_count": certificates_count,

        "completed_percent": completed_percent,
        "course_rankings": course_rankings,

    }