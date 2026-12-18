from django.db import transaction

from quiz.models import (
    Quiz,
    QuizAttempt,
)


class AttemptService:

    @staticmethod
    @transaction.atomic
    def start_attempt(user, quiz):

        last_attempt = QuizAttempt.objects.filter(
            user=user,
            quiz=quiz
        ).order_by("-attempt_number").first()

        if last_attempt:

            attempt_number = last_attempt.attempt_number + 1

        else:

            attempt_number = 1

        attempt = QuizAttempt.objects.create(

            user=user,

            quiz=quiz,

            attempt_number=attempt_number,

            remaining_seconds=quiz.duration_minutes * 60

        )

        return attempt