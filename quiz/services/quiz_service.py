from django.db import transaction

from quiz.forms import QuizForm


class QuizService:

    @staticmethod
    @transaction.atomic
    def create(form, lesson=None):
        quiz = form.save(commit=False)

        if lesson is not None:
            quiz.lesson = lesson

        quiz.save()

        return quiz


    @staticmethod
    @transaction.atomic
    def update(form):

        quiz = form.save()

        return quiz


    @staticmethod
    @transaction.atomic
    def delete(quiz):

        quiz.delete()