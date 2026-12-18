import json
from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from main.models import (
    Course,
    Lesson,
    LessonAnswer,
    LessonProgress,
    LessonQuestion,
    Result,
    UserProfile,
)
from quiz.models import (
    AnswerOption,
    Question,
    Quiz,
    QuizAttempt,
    StudentAnswer,
)
from quiz.forms import QuizForm
from quiz.services.result_service import ResultService


class TeacherQuizCreationTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="quiz-teacher",
            password="test-password",
            first_name="O'qituvchi",
            last_name="Testov",
        )
        profile, _ = UserProfile.objects.get_or_create(
            user=self.teacher
        )
        profile.role = "teacher"
        profile.save()

        self.course = Course.objects.create(
            teacher=self.teacher,
            title="Test course",
            description="",
            image="courses/test-course.png",
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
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
        self.assertContains(response, "Kurs va darsni tanlang")
        self.assertContains(response, "Dars / mavzu")
        self.assertContains(response, self.lesson.title)
        self.assertContains(
            response,
            f'data-course-id="{self.course.id}"',
        )

    def test_teacher_course_list_has_edit_and_public_view_actions(self):
        response = self.client.get(reverse("teacher_courses"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kursni tahrirlash")
        self.assertContains(response, "Kursni ko'rish")
        self.assertContains(
            response,
            reverse("teacher_course_detail", args=[self.course.id]),
        )
        self.assertContains(
            response,
            reverse("course_detail", args=[self.course.id]),
        )

    def test_assigned_teacher_can_view_course_without_enrollment_approval(self):
        response = self.client.get(
            reverse("course_detail", args=[self.course.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_course_teacher"])
        self.assertContains(response, "tasdiq talab qilinmaydi")
        self.assertContains(
            response,
            reverse("lesson_detail", args=[self.lesson.id]),
        )
        self.assertNotContains(response, "Kursga yozilish")

    def test_unenrolled_student_still_sees_enrollment_action(self):
        student = User.objects.create_user(username="course-student")
        self.client.force_login(student)

        response = self.client.get(
            reverse("course_detail", args=[self.course.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["is_course_teacher"])
        self.assertContains(response, "Kursga yozilish")

    def test_teacher_can_create_quiz_for_lesson(self):
        response = self.client.post(
            reverse("teacher_quiz_add", args=[self.lesson.id]),
            {
                "title": "Fractions quiz",
                "description": "Basic fractions",
                "course": self.course.id,
                "lesson": self.lesson.id,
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

    def test_teacher_can_choose_course_and_lesson_for_quiz(self):
        another_course = Course.objects.create(
            teacher=self.teacher,
            title="Another test course",
            description="",
        )
        another_lesson = Lesson.objects.create(
            course=another_course,
            title="Selected topic",
            video_url="https://example.com/selected-topic",
            content="Selected lesson content",
        )

        response = self.client.post(
            reverse("teacher_quiz_add", args=[self.lesson.id]),
            {
                "title": "Quiz for selected topic",
                "description": "",
                "course": another_course.id,
                "lesson": another_lesson.id,
                "passing_score": 70,
                "time_limit": 20,
                "is_active": "on",
                "show_result": "on",
                "show_correct_answers": "on",
            },
        )

        quiz = Quiz.objects.get(title="Quiz for selected topic")
        self.assertEqual(quiz.lesson, another_lesson)
        self.assertRedirects(
            response,
            reverse("teacher_quizzes", args=[another_lesson.id]),
        )

    def test_quiz_course_must_match_selected_lesson(self):
        another_course = Course.objects.create(
            teacher=self.teacher,
            title="Another test course",
            description="",
        )
        another_lesson = Lesson.objects.create(
            course=another_course,
            title="Another lesson",
            video_url="https://example.com/another-lesson",
            content="Another lesson content",
        )

        response = self.client.post(
            reverse("teacher_quiz_add", args=[self.lesson.id]),
            {
                "title": "Mismatched quiz",
                "course": self.course.id,
                "lesson": another_lesson.id,
                "passing_score": 70,
                "time_limit": 20,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("lesson", response.context["form"].errors)
        self.assertFalse(Quiz.objects.filter(title="Mismatched quiz").exists())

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

    def test_teacher_can_view_and_answer_student_question(self):
        student = User.objects.create_user(
            username="question-student",
            first_name="Ali",
            last_name="Valiyev",
        )
        question = LessonQuestion.objects.create(
            lesson=self.lesson,
            user=student,
            question="How do I solve this lesson exercise?",
        )

        response = self.client.get(reverse("teacher_questions"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "teacher_panel/student_questions.html")
        self.assertContains(response, question.question)

        response = self.client.post(
            reverse("teacher_answer_question", args=[question.id]),
            {"answer": "Start by applying the first rule from the lesson."},
        )
        self.assertRedirects(response, reverse("teacher_questions"))

        question.refresh_from_db()
        answer = LessonAnswer.objects.get(question=question)
        self.assertEqual(question.status, "answered")
        self.assertEqual(answer.mentor, self.teacher)
        self.assertEqual(
            answer.answer,
            "Start by applying the first rule from the lesson.",
        )

        self.client.force_login(student)
        response = self.client.get(
            reverse("chat_updates", args=[self.lesson.id])
        )
        question_payload = response.json()["questions"][0]
        answer_payload = question_payload["answers"][0]
        self.assertEqual(question_payload["user_name"], "Ali Valiyev")
        self.assertEqual(answer_payload["author_name"], "O'qituvchi Testov")
        self.assertEqual(answer_payload["author_role"], "O'qituvchi")

    def test_teacher_cannot_view_or_answer_question_from_another_course(self):
        other_teacher = User.objects.create_user(
            username="other-quiz-teacher",
            password="test-password",
        )
        other_profile, _ = UserProfile.objects.get_or_create(user=other_teacher)
        other_profile.role = "teacher"
        other_profile.save()
        other_course = Course.objects.create(
            teacher=other_teacher,
            title="Another course",
            description="",
        )
        other_lesson = Lesson.objects.create(
            course=other_course,
            title="Another lesson",
            video_url="https://example.com/other-video",
            content="Other lesson content",
        )
        student = User.objects.create_user(username="other-question-student")
        question = LessonQuestion.objects.create(
            lesson=other_lesson,
            user=student,
            question="A question from another course",
        )

        response = self.client.get(reverse("teacher_questions"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, question.question)

        response = self.client.get(
            reverse("teacher_answer_question", args=[question.id])
        )
        self.assertRedirects(response, reverse("teacher_questions"))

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

    def test_teacher_can_edit_question_from_question_list(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Editable quiz",
        )
        question = Question.objects.create(
            quiz=quiz,
            title="Original question",
            question_type="single",
            difficulty="easy",
            points=1,
        )

        list_response = self.client.get(
            reverse("teacher_quiz_questions", args=[quiz.id])
        )
        edit_url = reverse("teacher_question_edit", args=[question.id])
        self.assertContains(list_response, f'href="{edit_url}"')
        self.assertContains(list_response, "Tahrirlash")

        edit_response = self.client.get(edit_url)
        self.assertEqual(edit_response.status_code, 200)
        self.assertTemplateUsed(
            edit_response,
            "teacher_panel/question_edit.html",
        )
        self.assertContains(edit_response, "Original question")

        save_response = self.client.post(
            edit_url,
            {
                "title": "Updated question",
                "question_type": "single",
                "difficulty": "easy",
                "points": "2",
                "expected_answer": "",
                "expected_code": "",
                "code": "",
                "explanation": "",
                "is_required": "on",
                "is_active": "on",
            },
        )
        self.assertRedirects(
            save_response,
            reverse("teacher_quiz_questions", args=[quiz.id]),
        )
        question.refresh_from_db()
        self.assertEqual(question.title, "Updated question")
        self.assertEqual(question.points, 2)

    def test_teacher_can_delete_question_from_question_list(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Deletable quiz",
        )
        question = Question.objects.create(
            quiz=quiz,
            title="Question to delete",
        )
        delete_url = reverse("teacher_question_delete", args=[question.id])
        list_response = self.client.get(
            reverse("teacher_quiz_questions", args=[quiz.id])
        )

        self.assertContains(list_response, f'action="{delete_url}"')
        self.assertContains(list_response, "O‘chirish")

        get_response = self.client.get(delete_url)
        self.assertRedirects(
            get_response,
            reverse("teacher_quiz_questions", args=[quiz.id]),
        )
        self.assertTrue(Question.objects.filter(id=question.id).exists())

        delete_response = self.client.post(delete_url)
        self.assertRedirects(
            delete_response,
            reverse("teacher_quiz_questions", args=[quiz.id]),
        )
        self.assertFalse(Question.objects.filter(id=question.id).exists())

    def test_teacher_question_form_offers_ai_generation(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Fractions quiz",
        )

        response = self.client.get(
            reverse("teacher_question_add", args=[quiz.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI yordamida savol yaratish")
        self.assertContains(response, "Savollar soni")
        self.assertContains(
            response,
            reverse("quiz:generate_ai_question", args=[quiz.id]),
        )

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="test-model",
    )
    @patch("quiz.services.ai_question_generator.requests.post")
    def test_teacher_can_generate_question_for_selected_type(self, post):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Fractions quiz",
        )
        generated_question = {
            "title": "1/2 ning o'nli ko'rinishi qaysi?",
            "explanation": "1/2 = 0.5",
            "expected_answer": "",
            "code": "",
            "expected_code": "",
            "options": [
                {"text": "0.5", "is_correct": True},
                {"text": "0.25", "is_correct": False},
                {"text": "0.75", "is_correct": False},
                {"text": "1.5", "is_correct": False},
            ],
        }
        api_response = Mock()
        api_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "questions": [generated_question],
                    }),
                },
            }],
        }
        post.return_value = api_response

        response = self.client.post(
            reverse("quiz:generate_ai_question", args=[quiz.id]),
            data=json.dumps({
                "question_type": "single",
                "difficulty": "easy",
                "topic": "Oddiy kasrlar",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])
        self.assertEqual(
            response.json()["question"]["title"],
            generated_question["title"],
        )
        self.assertEqual(
            len(response.json()["question"]["options"]),
            4,
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["model"],
            "test-model",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"]["HTTP-Referer"],
            "https://stanfordeduai.up.railway.app",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"]["X-Title"],
            "Stanford EduAI",
        )
        self.assertNotIn(
            "response_format",
            post.call_args.kwargs["json"],
        )

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="test-model",
    )
    @patch("quiz.services.ai_question_generator.requests.post")
    def test_teacher_can_generate_and_save_multiple_questions(self, post):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Python quiz",
        )
        generated_questions = [
            {
                "title": f"Python savoli {index}",
                "explanation": "Izoh",
                "expected_answer": "",
                "code": "",
                "expected_code": "",
                "options": [
                    {"text": "To‘g‘ri javob", "is_correct": True},
                    {"text": "Noto‘g‘ri javob", "is_correct": False},
                ],
            }
            for index in range(1, 4)
        ]
        api_response = Mock()
        api_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "questions": generated_questions,
                    }),
                },
            }],
        }
        post.return_value = api_response

        response = self.client.post(
            reverse("quiz:generate_ai_question", args=[quiz.id]),
            data=json.dumps({
                "question_type": "single",
                "difficulty": "medium",
                "topic": "Python asoslari",
                "count": 3,
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["saved_count"], 3)
        self.assertEqual(Question.objects.filter(quiz=quiz).count(), 3)
        self.assertEqual(AnswerOption.objects.filter(
            question__quiz=quiz,
        ).count(), 6)
        self.assertEqual(
            list(
                Question.objects.filter(quiz=quiz)
                .order_by("order")
                .values_list("order", flat=True)
            ),
            [1, 2, 3],
        )

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="test-model",
    )
    @patch("quiz.services.ai_question_generator.requests.post")
    def test_provider_error_is_reported_instead_of_generic_failure(self, post):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Python quiz",
        )
        api_response = Mock()
        api_response.status_code = 402
        api_response.json.return_value = {"error": {"message": "Payment required"}}
        post.return_value = api_response

        response = self.client.post(
            reverse("quiz:generate_ai_question", args=[quiz.id]),
            data=json.dumps({
                "question_type": "single",
                "difficulty": "easy",
                "topic": "Python",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn("mablag‘ yoki limit", response.json()["error"])


class QuizAttemptRulesTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username="attempt-teacher")
        self.course = Course.objects.create(
            teacher=self.teacher,
            title="Attempt test course",
            description="",
            image="courses/attempt-test.png",
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title="Attempt test lesson",
            video_url="https://example.com/video",
            content="",
        )
        self.quiz = Quiz.objects.create(
            lesson=self.lesson,
            title="Attempt test quiz",
            time_limit=1,
        )
        self.client.force_login(self.teacher)

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_quiz_and_review_preserve_question_and_option_whitespace(self, _video_check):
        question = Question.objects.create(
            quiz=self.quiz,
            title='Natija?\n\nif x < 3:\n    print("  ha  ")',
        )
        option = AnswerOption.objects.create(
            question=question,
            text='  bir\n    ikki  ',
            is_correct=True,
        )
        attempt = QuizAttempt.objects.create(
            user=self.teacher, quiz=self.quiz, remaining_seconds=60,
        )
        expected_question = 'Natija?\n\nif x &lt; 3:\n    print(&quot;  ha  &quot;)'
        expected_option = '  bir\n    ikki  '

        for question_type in ("single", "true_false", "multiple"):
            with self.subTest(question_type=question_type):
                question.question_type = question_type
                question.save(update_fields=["question_type"])
                response = self.client.get(reverse("quiz:quiz_play", args=[attempt.id]))
                self.assertContains(
                    response,
                    f'<h4 class="mb-4 question-content">{expected_question}</h4>',
                )
                self.assertContains(
                    response,
                    f'<span class="question-content">{expected_option}</span>',
                )
                self.assertContains(response, "css/question_content.css")

        question.question_type = "single"
        question.save(update_fields=["question_type"])
        StudentAnswer.objects.create(
            attempt=attempt, question=question, selected_option=option,
        )
        response = self.client.get(reverse("quiz:quiz_review", args=[attempt.id]))
        self.assertContains(response, f'<h5 class="question-content">{expected_question}</h5>')
        self.assertContains(response, f'<div class="mt-2 question-content">{expected_option}</div>')

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_unlimited_attempts_use_five_minutes_and_resume_active_attempt(self, _video_check):
        for number in range(1, 13):
            response = self.client.get(reverse("quiz:quiz_start", args=[self.quiz.id]))
            attempt = QuizAttempt.objects.get(user=self.teacher, quiz=self.quiz, attempt_number=number)
            self.assertRedirects(
                response, reverse("quiz:quiz_play", args=[attempt.id]),
                fetch_redirect_response=False,
            )
            self.assertEqual(attempt.remaining_seconds, 300)
            if number == 1:
                resumed = self.client.get(reverse("quiz:quiz_start", args=[self.quiz.id]))
                self.assertRedirects(
                    resumed, reverse("quiz:quiz_play", args=[attempt.id]),
                    fetch_redirect_response=False,
                )
                self.assertEqual(QuizAttempt.objects.count(), 1)
            attempt.status = "submitted"
            attempt.save(update_fields=["status"])

    def test_quiz_form_cannot_change_the_five_minute_limit(self):
        for instance in (None, self.quiz):
            with self.subTest(existing=instance is not None):
                form = QuizForm(
                    data={
                        "lesson": self.lesson.id,
                        "title": "Fixed duration",
                        "passing_score": 60,
                        "time_limit": 90,
                    },
                    instance=instance,
                )
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.save().time_limit, 5)

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_attempt_number_is_not_reused_when_an_older_attempt_is_deleted(self, _video_check):
        QuizAttempt.objects.create(
            user=self.teacher, quiz=self.quiz, attempt_number=1, status="submitted",
        )
        deleted = QuizAttempt.objects.create(
            user=self.teacher, quiz=self.quiz, attempt_number=2, status="submitted",
        )
        QuizAttempt.objects.create(
            user=self.teacher, quiz=self.quiz, attempt_number=3, status="submitted",
        )
        deleted.delete()

        self.client.get(reverse("quiz:quiz_start", args=[self.quiz.id]))

        self.assertTrue(QuizAttempt.objects.filter(
            user=self.teacher, quiz=self.quiz, attempt_number=4, status="started",
        ).exists())

    @patch("main.views.lesson_views.requires_guide_completion", return_value=False)
    @patch("main.views.lesson_views.can_access_lesson_by_progress", return_value=True)
    @patch("main.views.lesson_views.can_access_course", return_value=True)
    def test_lesson_shows_retry_and_five_minutes_after_multiple_attempts(
        self, _course, _progress, _guide,
    ):
        for number in range(1, 4):
            QuizAttempt.objects.create(
                user=self.teacher, quiz=self.quiz,
                attempt_number=number, status="submitted",
            )
        response = self.client.get(reverse("lesson_detail", args=[self.lesson.id]))
        self.assertContains(response, "3 urinish")
        self.assertContains(response, "5 min")
        self.assertContains(response, f'href="{reverse("quiz:quiz_start", args=[self.quiz.id])}"')
        self.assertNotContains(response, "Ikki urinishdan foydalanildi.")

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_expired_quiz_finishes_even_before_last_question(self, _video_check):
        Question.objects.create(
            quiz=self.quiz,
            title="First question",
            order=1,
        )
        Question.objects.create(
            quiz=self.quiz,
            title="Last question",
            order=2,
        )
        attempt = QuizAttempt.objects.create(
            user=self.teacher,
            quiz=self.quiz,
            remaining_seconds=60,
        )
        QuizAttempt.objects.filter(pk=attempt.pk).update(
            started_at=timezone.now() - timedelta(seconds=301),
        )

        response = self.client.get(
            reverse("quiz:quiz_play", args=[attempt.id]),
            {"q": 1},
        )

        self.assertRedirects(
            response,
            reverse("quiz:quiz_finish", args=[attempt.id]),
        )
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "submitted")
        self.assertEqual(attempt.remaining_seconds, 0)

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_existing_attempt_uses_five_minutes_despite_old_quiz_setting(self, _video_check):
        Question.objects.create(quiz=self.quiz, title="Question")
        attempt = QuizAttempt.objects.create(user=self.teacher, quiz=self.quiz)
        QuizAttempt.objects.filter(pk=attempt.pk).update(
            started_at=timezone.now() - timedelta(seconds=61),
        )

        response = self.client.get(reverse("quiz:quiz_play", args=[attempt.id]))

        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "started")
        self.assertGreater(attempt.remaining_seconds, 0)

    def test_attempt_penalties_increase_by_ten_percent_and_stop_at_zero(self):
        question = Question.objects.create(
            quiz=self.quiz,
            title="Correct answer",
            points=1,
        )
        correct_option = AnswerOption.objects.create(
            question=question,
            text="Correct",
            is_correct=True,
        )
        for number, expected in ((1, 100), (2, 90), (3, 80), (10, 10), (11, 0), (12, 0)):
            with self.subTest(attempt=number):
                attempt = QuizAttempt.objects.create(
                    user=self.teacher,
                    quiz=self.quiz,
                    attempt_number=number,
                )
                answer = StudentAnswer.objects.create(
                    attempt=attempt,
                    question=question,
                    selected_option=correct_option,
                )

                result = ResultService.finish(attempt)

                attempt.refresh_from_db()
                answer.refresh_from_db()
                self.assertEqual(result["correct"], 1)
                self.assertEqual(answer.score, expected / 100)
                self.assertEqual(attempt.score, expected / 100)
                self.assertEqual(attempt.percentage, expected)
                self.assertEqual(attempt.penalty_percent, 100 - expected)

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_expired_post_cannot_save_a_late_answer(self, _video_check):
        question = Question.objects.create(quiz=self.quiz, title="Question")
        option = AnswerOption.objects.create(
            question=question, text="Correct", is_correct=True,
        )
        attempt = QuizAttempt.objects.create(user=self.teacher, quiz=self.quiz)
        QuizAttempt.objects.filter(pk=attempt.pk).update(
            started_at=timezone.now() - timedelta(seconds=301),
        )

        response = self.client.post(
            reverse("quiz:quiz_play", args=[attempt.id]),
            {"selected_option": option.id, "action": "finish"},
        )

        self.assertRedirects(response, reverse("quiz:quiz_finish", args=[attempt.id]))
        self.assertFalse(StudentAnswer.objects.filter(attempt=attempt).exists())
        attempt.refresh_from_db()
        self.assertEqual(attempt.percentage, 0)
        self.assertEqual(attempt.remaining_seconds, 0)

    @patch("quiz.views.student.requires_guide_completion", return_value=False)
    @patch("quiz.views.student.can_access_course", return_value=True)
    def test_expired_ajax_cannot_save_a_late_answer(self, _course, _guide):
        question = Question.objects.create(quiz=self.quiz, title="Question")
        option = AnswerOption.objects.create(
            question=question, text="Correct", is_correct=True,
        )
        attempt = QuizAttempt.objects.create(user=self.teacher, quiz=self.quiz)
        QuizAttempt.objects.filter(pk=attempt.pk).update(
            started_at=timezone.now() - timedelta(seconds=301),
        )

        response = self.client.post(reverse("quiz:save_answer_api"), {
            "attempt": attempt.id, "question": question.id, "selected_option": option.id,
        })

        self.assertEqual(response.status_code, 400)
        self.assertFalse(StudentAnswer.objects.filter(attempt=attempt).exists())
        attempt.refresh_from_db()
        self.assertEqual((attempt.status, attempt.percentage, attempt.remaining_seconds), ("submitted", 0, 0))

    @patch("quiz.views.student._guide_completion_redirect", return_value=None)
    def test_viewing_a_legacy_result_does_not_regrade_it(self, _video_check):
        question = Question.objects.create(quiz=self.quiz, title="Question", points=1)
        option = AnswerOption.objects.create(
            question=question, text="Correct", is_correct=True,
        )
        attempt = QuizAttempt.objects.create(
            user=self.teacher, quiz=self.quiz, attempt_number=2,
            status="submitted", score=0.8, percentage=80, is_passed=True,
        )
        answer = StudentAnswer.objects.create(
            attempt=attempt, question=question, selected_option=option,
            is_correct=True, score=0.8,
        )
        old_result = Result.objects.create(
            user=self.teacher, lesson=self.lesson,
            score=8, total_questions=10, percentage=80,
        )
        progress = LessonProgress.objects.create(
            user=self.teacher, lesson=self.lesson, completed=True, score=80,
        )
        option.is_correct = False
        option.save(update_fields=["is_correct"])

        response = self.client.get(reverse("quiz:quiz_finish", args=[attempt.id]))
        review = self.client.get(reverse("quiz:quiz_review", args=[attempt.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Try Again")
        self.assertEqual(review.status_code, 200)
        attempt.refresh_from_db()
        answer.refresh_from_db()
        old_result.refresh_from_db()
        progress.refresh_from_db()
        self.assertEqual((attempt.score, attempt.percentage, answer.score), (0.8, 80, 0.8))
        self.assertIsNone(attempt.penalty_percent)
        self.assertTrue(answer.is_correct)
        self.assertEqual((old_result.score, old_result.total_questions, old_result.percentage), (8, 10, 80))
        self.assertEqual((progress.completed, progress.score), (True, 80))

    def test_finish_counts_each_active_quiz_question_once(self):
        correct_question = Question.objects.create(
            quiz=self.quiz,
            title="Correct question",
            order=1,
        )
        correct_option = AnswerOption.objects.create(
            question=correct_question,
            text="Correct",
            is_correct=True,
        )
        wrong_option = AnswerOption.objects.create(
            question=correct_question,
            text="Wrong",
            is_correct=False,
        )
        wrong_question = Question.objects.create(
            quiz=self.quiz,
            title="Wrong question",
            order=2,
        )
        wrong_question_option = AnswerOption.objects.create(
            question=wrong_question,
            text="Correct",
            is_correct=True,
        )
        Question.objects.create(
            quiz=self.quiz,
            title="Unanswered question",
            order=3,
        )
        inactive_question = Question.objects.create(
            quiz=self.quiz,
            title="Inactive question",
            is_active=False,
        )
        inactive_option = AnswerOption.objects.create(
            question=inactive_question,
            text="Correct",
            is_correct=True,
        )
        other_lesson = Lesson.objects.create(
            course=self.course,
            title="Other lesson",
            content="",
        )
        other_quiz = Quiz.objects.create(
            lesson=other_lesson,
            title="Other quiz",
        )
        other_question = Question.objects.create(
            quiz=other_quiz,
            title="Other quiz question",
        )
        other_option = AnswerOption.objects.create(
            question=other_question,
            text="Correct",
            is_correct=True,
        )
        attempt = QuizAttempt.objects.create(
            user=self.teacher,
            quiz=self.quiz,
        )

        StudentAnswer.objects.create(
            attempt=attempt,
            question=correct_question,
            selected_option=correct_option,
        )
        StudentAnswer.objects.create(
            attempt=attempt,
            question=correct_question,
            selected_option=wrong_option,
        )
        StudentAnswer.objects.create(
            attempt=attempt,
            question=wrong_question,
            selected_option=wrong_question_option,
        )
        StudentAnswer.objects.create(
            attempt=attempt,
            question=inactive_question,
            selected_option=inactive_option,
        )
        StudentAnswer.objects.create(
            attempt=attempt,
            question=other_question,
            selected_option=other_option,
        )
        Result.objects.create(
            user=self.teacher,
            lesson=self.lesson,
            score=11,
            total_questions=10,
            percentage=110,
        )
        LessonProgress.objects.create(
            user=self.teacher,
            lesson=self.lesson,
            completed=True,
            score=110,
        )

        result = ResultService.finish(attempt)

        attempt.refresh_from_db()
        stored_result = Result.objects.get(
            user=self.teacher,
            lesson=self.lesson,
        )
        progress = LessonProgress.objects.get(
            user=self.teacher,
            lesson=self.lesson,
        )
        self.assertEqual(
            (result["correct"], result["wrong"], result["unanswered"], result["total"]),
            (1, 1, 1, 3),
        )
        self.assertEqual(
            result["correct"] + result["wrong"] + result["unanswered"],
            result["total"],
        )
        self.assertEqual(attempt.percentage, 33.33)
        self.assertLessEqual(attempt.percentage, 100)
        self.assertEqual(stored_result.percentage, 33)
        self.assertEqual(stored_result.score, 1)
        self.assertEqual(progress.score, 33)
        self.assertFalse(progress.completed)
        self.assertEqual(len(ResultService.get_attempt_answers(attempt)), 2)
