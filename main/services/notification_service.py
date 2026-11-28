from main.models import (
    LessonAnswer,
    MentorNotification,
)

from telegram_bot.sender import (
    send_telegram_message
)


class NotificationService:

    @staticmethod
    def notify_student_answer(answer):

        # Website notification
        answer.is_read = False
        answer.save(update_fields=["is_read"])

        # Telegram notification
        send_telegram_message(
            f"""
📩 Sizning savolingizga mentor javob berdi!

📚 Dars:
{answer.question.lesson.title}

💬 Javob:
{answer.answer}
"""
        )

    @staticmethod
    def notify_mentor_question(question):

        MentorNotification.objects.create(
            question=question
        )

        send_telegram_message(
            f"""
📩 Yangi savol

👤 Talaba:
{question.user.username}

📚 Dars:
{question.lesson.title}

❓ Savol:

{question.question}
"""
        )