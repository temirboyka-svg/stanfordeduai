from main.models import (
    MentorNotification,
    MentorStudent,
)

from main.telegram_utils import send_telegram_message_to_user


class NotificationService:

    @staticmethod
    def notify_student_answer(answer):

        # Website notification
        answer.is_read = False
        answer.save(update_fields=["is_read"])

        # Telegram notification
        send_telegram_message_to_user(
            answer.question.user,
            f"""
📩 Sizning savolingizga mentor javob berdi!

📚 Dars:
{answer.question.lesson.title}

👨‍🏫 Mentor:
{answer.mentor.username}

💬 Javob:
{answer.answer}
"""
        )

    @staticmethod
    def notify_mentor_question(question):

        MentorNotification.objects.create(
            question=question
        )

        message = f"""
📩 Yangi savol

👤 Talaba:
{question.user.username}

📚 Dars:
{question.lesson.title}

❓ Savol:

{question.question}
"""
        mentors = MentorStudent.objects.filter(
            student=question.user,
            mentor__userprofile__role="mentor",
        ).select_related("mentor")
        for mentor_student in mentors:
            send_telegram_message_to_user(
                mentor_student.mentor,
                message,
            )
