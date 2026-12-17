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
