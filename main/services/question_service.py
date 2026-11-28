from main.models import (
    Lesson,
    LessonQuestion,
    MentorNotification,
)

from main.telegram_utils import (
    send_telegram_message,
)


class QuestionService:

    @staticmethod
    def create_question(
        lesson,
        user,
        question_text,
        attachment=None,
    ):

        question = LessonQuestion.objects.create(
            lesson=lesson,
            user=user,
            question=question_text,
            attachment=attachment,
        )

        MentorNotification.objects.create(
            question=question
        )

        send_telegram_message(
            f"""
📩 Yangi savol

👤 Talaba:
{user.username}

📚 Dars:
{lesson.title}

❓ Savol:

{question.question}
"""
        )

        return question