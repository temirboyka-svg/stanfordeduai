from html import unescape
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from main.models import (
    Course,
    Lesson,
    LessonAnswer,
    LessonQuestion,
    MentorStudent,
    UserProfile,
)
from main.services.notification_service import NotificationService
from main.services.question_service import QuestionService
from main.telegram_utils import send_telegram_message_to_user


class TelegramConnectTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="telegram_user",
            password="test-password",
        )
        self.client.force_login(self.user)

    @override_settings(
        BOT_TOKEN="123456:test-token",
        BOT_USERNAME="stanfordeduai_bot",
    )
    def test_connect_page_launches_app_and_keeps_web_fallback(self):
        response = self.client.get(reverse("generate_telegram_token"))

        self.assertEqual(response.status_code, 200)
        profile = UserProfile.objects.get(user=self.user)
        content = unescape(response.content.decode())
        self.assertIn(
            f"tg://resolve?domain=stanfordeduai_bot&start={profile.telegram_token}",
            content,
        )
        self.assertIn(
            f"https://t.me/stanfordeduai_bot?start={profile.telegram_token}",
            content,
        )

    @override_settings(BOT_TOKEN="123456:test-token", BOT_USERNAME="")
    def test_connect_page_fails_clearly_without_bot_username(self):
        response = self.client.get(reverse("generate_telegram_token"))

        self.assertEqual(response.status_code, 500)
        self.assertContains(response, "BOT_TOKEN va BOT_USERNAME", status_code=500)


class TelegramNotificationTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="student",
            password="test-password",
        )
        self.mentor = User.objects.create_user(
            username="mentor",
            password="test-password",
        )
        self.other_mentor = User.objects.create_user(
            username="other_mentor",
            password="test-password",
        )
        UserProfile.objects.filter(user=self.student).update(
            role="student",
            telegram_chat_id="student-chat",
        )
        UserProfile.objects.filter(user=self.mentor).update(
            role="mentor",
            telegram_chat_id="mentor-chat",
        )
        UserProfile.objects.filter(user=self.other_mentor).update(
            role="mentor",
            telegram_chat_id="other-mentor-chat",
        )
        course = Course.objects.create(
            title="Python",
            description="Python kursi",
        )
        self.lesson = Lesson.objects.create(
            course=course,
            title="Birinchi dars",
            content="Dars matni",
        )
        MentorStudent.objects.create(
            mentor=self.mentor,
            student=self.student,
        )

    @override_settings(
        BOT_TOKEN="123456:test-token",
        BOT_ADMIN_CHAT_ID="admin-chat",
    )
    @patch("main.telegram_utils.requests.post")
    def test_user_message_uses_that_users_chat_not_admin_chat(self, post):
        post.return_value = Mock(ok=True, status_code=200)

        send_telegram_message_to_user(self.student, "test")

        self.assertEqual(post.call_args.kwargs["data"]["chat_id"], "student-chat")
        self.assertIn("123456:test-token", post.call_args.args[0])

    @patch("main.services.notification_service.send_telegram_message_to_user")
    def test_new_question_is_sent_only_to_assigned_mentor(self, send_message):
        question = QuestionService.create_question(
            lesson=self.lesson,
            user=self.student,
            question_text="Savol matni",
        )

        send_message.assert_called_once()
        self.assertEqual(send_message.call_args.args[0], self.mentor)
        self.assertIn("Savol matni", send_message.call_args.args[1])
        self.assertTrue(question.mentornotification_set.exists())

    @patch("main.services.notification_service.send_telegram_message_to_user")
    def test_mentor_answer_notification_goes_to_question_owner(self, send_message):
        question = LessonQuestion.objects.create(
            lesson=self.lesson,
            user=self.student,
            question="Savol matni",
        )
        answer = LessonAnswer.objects.create(
            question=question,
            mentor=self.mentor,
            answer="Javob matni",
        )

        NotificationService.notify_student_answer(answer)

        send_message.assert_called_once()
        self.assertEqual(send_message.call_args.args[0], self.student)
        self.assertIn("Javob matni", send_message.call_args.args[1])
