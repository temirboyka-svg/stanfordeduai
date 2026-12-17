from main.models import LessonQuestion

from main.services.notification_service import NotificationService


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

        NotificationService.notify_mentor_question(question)

        return question
