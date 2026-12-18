from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from main.models import (
    Assignment,
    AssignmentSubmission,
    Course,
    CourseEnrollment,
    Lesson,
    LessonProgress,
    MentorStudent,
    Result,
    UserProfile,
)
from main.services.statistics_service import (
    average_assignment_percentage,
    build_results_ranking,
    student_dashboard_statistics,
)
from quiz.models import Quiz, QuizAttempt


class StudentProgressCalculationTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="progress-student",
            password="test-password",
        )
        self.profile = UserProfile.objects.get(user=self.student)
        self.profile.role = "student"
        self.profile.save(update_fields=["role"])

    def create_course(self, title):
        return Course.objects.create(
            title=title,
            description="",
            image="",
        )

    def create_lesson(self, course, title):
        return Lesson.objects.create(
            course=course,
            title=title,
            content="",
        )

    def test_profile_progress_counts_unique_lessons_in_approved_courses(self):
        enrolled_course = self.create_course("Enrolled")
        first_lesson = self.create_lesson(enrolled_course, "First")
        self.create_lesson(enrolled_course, "Second")
        CourseEnrollment.objects.create(
            student=self.student,
            course=enrolled_course,
            status="approved",
        )

        pending_course = self.create_course("Pending")
        pending_lesson = self.create_lesson(pending_course, "Pending lesson")
        CourseEnrollment.objects.create(
            student=self.student,
            course=pending_course,
            status="pending",
        )

        LessonProgress.objects.create(
            user=self.student,
            lesson=first_lesson,
            completed=True,
        )
        LessonProgress.objects.create(
            user=self.student,
            lesson=first_lesson,
            completed=True,
        )
        LessonProgress.objects.create(
            user=self.student,
            lesson=pending_lesson,
            completed=True,
        )

        self.client.force_login(self.student)
        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["completed_lessons"], 1)
        self.assertEqual(response.context["progress"], 50)

    def test_dashboard_progress_only_counts_submissions_for_enrolled_assignments(self):
        enrolled_course = self.create_course("Enrolled")
        lesson = self.create_lesson(enrolled_course, "Lesson")
        CourseEnrollment.objects.create(
            student=self.student,
            course=enrolled_course,
            status="approved",
        )
        enrolled_assignments = [
            Assignment.objects.create(
                lesson=lesson,
                title=f"Enrolled assignment {index}",
                description="",
            )
            for index in range(2)
        ]

        pending_course = self.create_course("Pending")
        pending_lesson = self.create_lesson(pending_course, "Pending lesson")
        CourseEnrollment.objects.create(
            student=self.student,
            course=pending_course,
            status="pending",
        )
        pending_assignments = [
            Assignment.objects.create(
                lesson=pending_lesson,
                title=f"Pending assignment {index}",
                description="",
            )
            for index in range(2)
        ]

        for assignment in (enrolled_assignments[0], *pending_assignments):
            AssignmentSubmission.objects.create(
                assignment=assignment,
                student=self.student,
            )

        statistics = student_dashboard_statistics(self.student)

        self.assertEqual(statistics["total_assignments"], 2)
        self.assertEqual(statistics["submitted_assignments"], 1)
        self.assertEqual(statistics["completed_percent"], 50)

    def test_lesson_assignment_progress_uses_assignment_maximum(self):
        course = self.create_course("Scored assignments")
        lesson = self.create_lesson(course, "Scored lesson")
        CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status="approved",
        )
        assignment = Assignment.objects.create(
            lesson=lesson,
            title="Ten-point assignment",
            description="",
            score=10,
        )
        AssignmentSubmission.objects.create(
            assignment=assignment,
            student=self.student,
            score=5,
            status="checked",
        )

        self.client.force_login(self.student)
        response = self.client.get(
            reverse("lesson_detail", args=[lesson.pk]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_score"], 5)
        self.assertEqual(response.context["max_score"], 10)
        self.assertEqual(response.context["progress"], 50)

    def test_assignment_average_uses_best_attempt_per_assignment(self):
        course = self.create_course("Best attempts")
        lesson = self.create_lesson(course, "Lesson")
        assignment = Assignment.objects.create(
            lesson=lesson,
            title="Assignment",
            description="",
            score=10,
        )
        for score in (4, 8):
            AssignmentSubmission.objects.create(
                assignment=assignment,
                student=self.student,
                score=score,
                status="checked",
            )

        submissions = AssignmentSubmission.objects.filter(
            assignment=assignment,
            status="checked",
        ).select_related("assignment")

        self.assertEqual(average_assignment_percentage(submissions), 80)

    def test_course_ranking_uses_best_attempt_per_quiz_and_caps_percentage(self):
        self.profile.class_name = "10-A"
        self.profile.save(update_fields=["class_name"])
        self.student.refresh_from_db()
        course = self.create_course("Ranked course")
        lesson = self.create_lesson(course, "Ranked lesson")
        CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status="approved",
        )
        quiz = Quiz.objects.create(
            lesson=lesson,
            title="Quiz",
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status="submitted",
            percentage=110,
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status="submitted",
            percentage=80,
        )

        statistics = student_dashboard_statistics(self.student)

        self.assertEqual(
            statistics["course_rankings"][0]["students"][0]["score"],
            100,
        )

    def test_result_rankings_cap_legacy_percentages(self):
        lesson = self.create_lesson(
            self.create_course("Legacy percentage"),
            "Lesson",
        )
        Result.objects.create(
            user=self.student,
            lesson=lesson,
            score=11,
            total_questions=10,
            percentage=110,
        )

        rankings = build_results_ranking()

        self.assertEqual(rankings["ranking"][0]["test_avg"], 100)
        self.assertEqual(rankings["top_test_students"][0]["avg_score"], 100)


class SharedCourseRankingTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username="rank-admin", password="test")
        self.teacher = self.create_user("rank-teacher", "teacher")
        self.other_teacher = self.create_user("other-teacher", "teacher")
        self.mentor = self.create_user("rank-mentor", "mentor")
        self.course = Course.objects.create(title="Python", description="", teacher=self.teacher)
        self.lesson = Lesson.objects.create(course=self.course, title="Lesson", content="")
        self.quiz = Quiz.objects.create(lesson=self.lesson, title="Quiz")
        self.students = [
            self.create_user(f"rank-student-{index}", "student", "9-A")
            for index in range(6)
        ]
        for student in self.students:
            CourseEnrollment.objects.create(student=student, course=self.course, status="approved")

        for student, score in zip(self.students[1:4], (95, 85, 70)):
            QuizAttempt.objects.create(user=student, quiz=self.quiz, status="submitted", percentage=score)
        QuizAttempt.objects.create(user=self.students[0], quiz=self.quiz, status="submitted", percentage=100)
        QuizAttempt.objects.create(user=self.students[0], quiz=self.quiz, status="submitted", percentage=80)
        second_quiz = Quiz.objects.create(lesson=self.lesson, title="Second quiz")
        QuizAttempt.objects.create(user=self.students[0], quiz=second_quiz, status="submitted", percentage=80)
        Result.objects.create(user=self.students[0], lesson=self.lesson, score=5, percentage=50)
        Result.objects.create(user=self.students[4], lesson=self.lesson, score=6, percentage=60)
        QuizAttempt.objects.create(user=self.students[5], quiz=self.quiz, status="submitted", percentage=50)
        assignment = Assignment.objects.create(
            lesson=self.lesson, title="Task", description="", score=10,
        )
        for score in (4, 5):
            AssignmentSubmission.objects.create(
                assignment=assignment, student=self.students[0], score=score, status="checked",
            )
        MentorStudent.objects.create(mentor=self.mentor, student=self.students[0])
        MentorStudent.objects.create(mentor=self.mentor, student=self.students[5])

        other_course = Course.objects.create(title="Other", description="", teacher=self.other_teacher)
        other_lesson = Lesson.objects.create(course=other_course, title="Other lesson", content="")
        other_quiz = Quiz.objects.create(lesson=other_lesson, title="Other quiz")
        outsider = self.create_user("other-course-student", "student", "9-A")
        CourseEnrollment.objects.create(student=outsider, course=other_course, status="approved")
        QuizAttempt.objects.create(user=outsider, quiz=other_quiz, status="submitted", percentage=100)

        other_class = self.create_user("other-class-student", "student", "9-B")
        CourseEnrollment.objects.create(student=other_class, course=self.course, status="approved")
        QuizAttempt.objects.create(user=other_class, quiz=self.quiz, status="submitted", percentage=100)
        pending = self.create_user("pending-student", "student", "9-A")
        CourseEnrollment.objects.create(student=pending, course=self.course, status="pending")
        QuizAttempt.objects.create(user=pending, quiz=self.quiz, status="submitted", percentage=100)

    def create_user(self, username, role, class_name=""):
        user = User.objects.create_user(username=username)
        profile = user.userprofile
        profile.role = role
        profile.class_name = class_name
        profile.save(update_fields=["role", "class_name"])
        return user

    def get_rankings(self, user, url):
        self.client.force_login(user)
        response = self.client.get(reverse(url))
        self.assertEqual(response.status_code, 200)
        return response.context["course_rankings"]

    def test_role_views_share_scores_and_mentor_only_sees_assigned_top_five(self):
        admin_groups = self.get_rankings(self.admin, "results_list")
        teacher_groups = self.get_rankings(self.teacher, "teacher_dashboard")
        teacher_statistics = self.get_rankings(self.teacher, "teacher_statistics")
        student_groups = self.get_rankings(self.students[0], "student_dashboard")
        mentor_groups = self.get_rankings(self.mentor, "mentor_dashboard")

        def group(groups):
            return next(item for item in groups if item["course"] == self.course and item["class_name"] == "9-A")

        def rows(groups):
            return [(row["user"].id, row["rank"], row["score"]) for row in group(groups)["students"]]

        expected = [
            (self.students[0].id, 1, 74),
            (self.students[1].id, 2, 95),
            (self.students[2].id, 3, 85),
            (self.students[3].id, 4, 70),
            (self.students[4].id, 5, 60),
        ]
        self.assertEqual(rows(admin_groups), expected)
        self.assertEqual(rows(teacher_groups), expected)
        self.assertEqual(rows(teacher_statistics), expected)
        self.assertEqual(rows(student_groups), expected)
        self.assertEqual(rows(mentor_groups), [expected[0]])
        self.assertTrue(all(item["course"].teacher_id == self.teacher.id for item in teacher_groups))
        self.assertEqual([item["class_name"] for item in student_groups], ["9-A"])

    def test_teacher_statistics_filters_keep_global_rank_and_course_scope(self):
        profile = self.students[0].userprofile
        profile.club_memberships = "IT"
        profile.save(update_fields=["club_memberships"])
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("teacher_statistics"), {
            "class_name": "9-A",
            "course_id": str(self.course.id),
            "club_memberships": "IT",
        })
        self.assertEqual(response.status_code, 200)
        groups = response.context["course_rankings"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(
            [(row["user"].id, row["rank"]) for row in groups[0]["students"]],
            [(self.students[0].id, 1)],
        )
        other_course = Course.objects.get(teacher=self.other_teacher)
        response = self.client.get(
            reverse("teacher_statistics"), {"course_id": str(other_course.id)},
        )
        self.assertEqual(response.context["course_rankings"], [])

    def test_assignment_only_scores_ignore_unchecked_and_other_class_tasks(self):
        student = self.create_user("assignment-only", "student", "8-A")
        CourseEnrollment.objects.create(student=student, course=self.course, status="approved")
        assignment = Assignment.objects.create(
            lesson=self.lesson, title="Task", description="", score=10,
        )
        AssignmentSubmission.objects.create(
            assignment=assignment, student=student, score=8, status="checked",
        )
        AssignmentSubmission.objects.create(
            assignment=assignment, student=student, score=10, status="pending",
        )
        other_class_task = Assignment.objects.create(
            lesson=self.lesson, title="Other class", description="", score=10,
            target_class_name="8-B",
        )
        AssignmentSubmission.objects.create(
            assignment=other_class_task, student=student, score=0, status="checked",
        )
        QuizAttempt.objects.create(
            user=student, quiz=self.quiz, status="started", percentage=10,
        )

        rankings = self.get_rankings(student, "student_dashboard")
        row = rankings[0]["students"][0]
        self.assertEqual(row["score"], 80)
        self.assertFalse(row["has_tests"])
        self.assertTrue(row["has_assignments"])

    def test_complete_zero_scores_rank_above_incomplete_high_scores(self):
        complete = self.create_user("complete-zero", "student", "8-B")
        complete_higher = self.create_user("complete-higher", "student", "8-B")
        test_only = self.create_user("test-only", "student", "8-B")
        task_only = self.create_user("task-only", "student", "8-B")
        for student in (complete, complete_higher, test_only, task_only):
            CourseEnrollment.objects.create(
                student=student, course=self.course, status="approved",
            )
        for student, percentage in ((complete, 0), (complete_higher, 10), (test_only, 100)):
            QuizAttempt.objects.create(
                user=student, quiz=self.quiz, status="submitted", percentage=percentage,
            )
        assignment = Assignment.objects.create(
            lesson=self.lesson, title="Task", description="", score=10,
        )
        for student, score in ((complete, 0), (complete_higher, 1), (task_only, 10)):
            AssignmentSubmission.objects.create(
                assignment=assignment, student=student, score=score, status="checked",
            )
        AssignmentSubmission.objects.create(
            assignment=assignment, student=test_only, score=10, status="pending",
        )

        rankings = self.get_rankings(complete, "student_dashboard")
        rows = rankings[0]["students"]
        self.assertEqual(
            [row["user"] for row in rows],
            [complete_higher, complete, test_only, task_only],
        )
        self.assertEqual([row["score"] for row in rows], [10, 0, 100, 100])
        self.assertFalse(rows[2]["has_assignments"])
