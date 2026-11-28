from django.db import transaction

from quiz.models import (
    StudentAnswer,
    StudentSelectedOption,
    AnswerOption,
)


class AnswerService:

    # ==========================================================
    # PUBLIC METHOD
    # ==========================================================

    @staticmethod
    @transaction.atomic
    def save_answer(
        attempt,
        question,
        selected_option_id=None,
        text_answer="",
        code_answer="",
    ):

        answer, _ = StudentAnswer.objects.get_or_create(
            attempt=attempt,
            question=question,
        )

        AnswerService._reset(answer)

        qtype = question.question_type

        if qtype in ["single", "true_false"]:

            AnswerService._save_single(
                answer,
                question,
                selected_option_id,
            )

        elif qtype == "multiple":

            AnswerService._save_multiple(
                answer,
                question,
                selected_option_id,
            )

        elif qtype == "short_text":

            AnswerService._save_short_text(
                answer,
                text_answer,
            )

        elif qtype == "essay":

            AnswerService._save_essay(
                answer,
                text_answer,
            )

        elif qtype == "code":

            AnswerService._save_code(
                answer,
                code_answer,
            )

        answer.save()

        return answer

    # ==========================================================
    # RESET
    # ==========================================================

    @staticmethod
    def _reset(answer):

        answer.selected_option = None

        answer.text_answer = ""

        answer.code_answer = ""

        answer.is_correct = False

        answer.score = 0

        StudentSelectedOption.objects.filter(
            answer=answer
        ).delete()

    # ==========================================================
    # SINGLE
    # ==========================================================

    @staticmethod
    def _save_single(
        answer,
        question,
        selected_option_id,
    ):

        if not selected_option_id:
            return

        option = AnswerOption.objects.get(
            pk=int(selected_option_id),
            question=question,
        )

        answer.selected_option = option

        if option.is_correct:

            answer.is_correct = True

            answer.score = question.points

    # ==========================================================
    # MULTIPLE
    # ==========================================================

    @staticmethod
    def _save_multiple(
        answer,
        question,
        selected_option_ids,
    ):

        if not selected_option_ids:
            return

        if not isinstance(
            selected_option_ids,
            list,
        ):
            selected_option_ids = [
                selected_option_ids
            ]

        selected_ids = []

        for option_id in selected_option_ids:

            option = AnswerOption.objects.get(
                pk=int(option_id),
                question=question,
            )

            StudentSelectedOption.objects.create(
                answer=answer,
                option=option,
            )

            selected_ids.append(option.id)

        correct_ids = set(

            question.options.filter(
                is_correct=True
            ).values_list(
                "id",
                flat=True,
            )

        )

        if set(selected_ids) == correct_ids:

            answer.is_correct = True

            answer.score = question.points

    # ==========================================================
    # SHORT TEXT
    # ==========================================================

    @staticmethod
    def _save_short_text(
        answer,
        text,
    ):

        answer.text_answer = text.strip()

    # ==========================================================
    # ESSAY
    # ==========================================================

    @staticmethod
    def _save_essay(
        answer,
        text,
    ):

        answer.text_answer = text.strip()

    # ==========================================================
    # CODE
    # ==========================================================

    @staticmethod
    def _save_code(
        answer,
        code,
    ):

        answer.code_answer = code