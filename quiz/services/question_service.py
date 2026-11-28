from django.db import transaction

from quiz.models import (
    Quiz,
    Question,
)


class QuestionService:

    @staticmethod
    @transaction.atomic
    def create(form, quiz):

        question = form.save(commit=False)

        question.quiz = quiz

        if question.order == 1:

            last = Question.objects.filter(
                quiz=quiz
            ).order_by("-order").first()

            if last:

                question.order = last.order + 1

        question.save()

        return question

    @staticmethod
    @transaction.atomic
    def update(form):

        return form.save()

    @staticmethod
    @transaction.atomic
    def delete(question):

        question.delete()