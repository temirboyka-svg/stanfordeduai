from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from main.models import Course, Lesson, UserProfile
from quiz.models import AnswerOption, Question, Quiz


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
        self.assertTemplateUsed(response, "teacher_panel/quiz_list.html")

    def test_teacher_can_edit_quiz(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Old title",
        )

        response = self.client.post(
            reverse("teacher_quiz_edit", args=[quiz.id]),
            {
                "title": "Updated title",
                "description": "Updated description",
                "passing_score": 75,
                "time_limit": 25,
                "is_active": "on",
                "show_result": "on",
                "show_correct_answers": "on",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        quiz.refresh_from_db()
        self.assertEqual(quiz.title, "Updated title")
        self.assertEqual(quiz.description, "Updated description")

    def test_teacher_can_add_question_and_answer_option(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Fractions quiz",
        )

        response = self.client.post(
            reverse("teacher_question_add", args=[quiz.id]),
            {
                "title": "What is 1/2 as a decimal?",
                "question_type": "single",
                "difficulty": "easy",
                "points": 1,
                "time_limit": 60,
                "is_required": "on",
                "is_active": "on",
                "option_text": ["0.5", "0.25"],
                "correct_option": "0",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        question = Question.objects.get(quiz=quiz)
        self.assertTemplateUsed(response, "teacher_panel/questions.html")
        self.assertEqual(question.options.count(), 2)
        self.assertTrue(question.options.get(text="0.5").is_correct)

        response = self.client.post(
            reverse("teacher_option_add", args=[question.id]),
            {
                "text": "0.75",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        option = AnswerOption.objects.get(question=question, text="0.75")
        self.assertFalse(option.is_correct)
        self.assertTemplateUsed(response, "teacher_panel/options.html")
