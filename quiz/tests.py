from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from main.models import Course, Lesson, UserProfile
from quiz.models import Quiz


class TeacherQuizCreationTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="quiz-teacher",
            password="test-password",
        )
        profile, _ = UserProfile.objects.get_or_create(
            user=self.teacher
        )
        profile.role = "teacher"
        profile.save()

        course = Course.objects.create(
            teacher=self.teacher,
            title="Test course",
            description="",
        )
        self.lesson = Lesson.objects.create(
            course=course,
            title="Test lesson",
            video_url="https://example.com/video",
            content="Lesson content",
        )
        self.client.login(
            username="quiz-teacher",
            password="test-password",
        )

    def test_quiz_add_page_loads(self):
        response = self.client.get(
            reverse("teacher_quiz_add", args=[self.lesson.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "teacher_panel/quiz_add.html")

    def test_teacher_can_create_quiz_for_lesson(self):
        response = self.client.post(
            reverse("teacher_quiz_add", args=[self.lesson.id]),
            {
                "title": "Fractions quiz",
                "description": "Basic fractions",
                "passing_score": 70,
                "time_limit": 20,
                "is_active": "on",
                "show_result": "on",
                "show_correct_answers": "on",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Quiz.objects.count(), 1)
        quiz = Quiz.objects.get()
        self.assertEqual(quiz.lesson, self.lesson)
        self.assertEqual(quiz.title, "Fractions quiz")
        self.assertTemplateUsed(response, "teacher_panel/tests.html")
