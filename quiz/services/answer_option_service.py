from django.db import transaction
from quiz.models import AnswerOption
from django.core.exceptions import ValidationError





class AnswerOptionService:

    @staticmethod
    @transaction.atomic
    # ==========================================================
    # PUBLIC SYNC
    # ==========================================================

    @staticmethod
    @transaction.atomic
    def sync(
            question,
            request,
    ):

        AnswerOptionService.validate(

            question,

            request,

        )


        existing_ids = set(

            question.options.values_list(
                "id",
                flat=True,
            )

        )

        processed_ids = set()

        # -------------------------------------
        # Update existing options
        # -------------------------------------

        AnswerOptionService._update_existing(

            question,

            request,

            existing_ids,

            processed_ids,

        )

        # -------------------------------------
        # Create new options
        # -------------------------------------

        AnswerOptionService._create_new(

            question,

            request,

            processed_ids,

        )

        # -------------------------------------
        # Remove deleted options
        # -------------------------------------

        AnswerOptionService._remove_unused(

            question,

            existing_ids,

            processed_ids,

        )

        return question.options.order_by(
            "order"
        )




    # ==========================================================
    # UPDATE EXISTING OPTIONS
    # ==========================================================

    @staticmethod
    def _update_existing(
        question,
        request,
        existing_ids,
        processed_ids,
    ):

        index = 1

        while True:

            option_key = f"option_{index}"

            if option_key not in request.POST:
                break

            option_id = request.POST.get(
                f"option_id_{index}"
            )

            text = request.POST.get(
                option_key,
                ""
            ).strip()

            is_correct = (
                request.POST.get(
                    f"correct_{index}"
                )
                is not None
            )

            order = index

            image = request.FILES.get(
                f"option_image_{index}"
            )

            # ------------------------------------------
            # Existing Option
            # ------------------------------------------

            if option_id:

                try:

                    option = AnswerOption.objects.get(

                        pk=option_id,

                        question=question,

                    )

                except AnswerOption.DoesNotExist:

                    index += 1

                    continue

                option.text = text

                option.is_correct = is_correct

                option.order = order

                if image:

                    option.image = image

                option.save()

                processed_ids.add(
                    option.id
                )

            index += 1



    # ==========================================================
    # CREATE NEW OPTIONS
    # ==========================================================

    @staticmethod
    def _create_new(
        question,
        request,
        processed_ids,
    ):

        index = 1

        while True:

            option_key = f"option_{index}"

            if option_key not in request.POST:
                break

            option_id = request.POST.get(
                f"option_id_{index}"
            )

            # ------------------------------------------
            # Already exists
            # ------------------------------------------

            if option_id:

                index += 1

                continue

            text = request.POST.get(
                option_key,
                ""
            ).strip()

            if not text:

                index += 1

                continue

            is_correct = (
                request.POST.get(
                    f"correct_{index}"
                )
                is not None
            )

            image = request.FILES.get(
                f"option_image_{index}"
            )

            option = AnswerOption.objects.create(

                question=question,

                text=text,

                is_correct=is_correct,

                order=index,

                image=image if image else None,

            )

            processed_ids.add(
                option.id
            )

            index += 1





    # ==========================================================
    # REMOVE UNUSED OPTIONS
    # ==========================================================

    @staticmethod
    def _remove_unused(
        question,
        existing_ids,
        processed_ids,
    ):

        remove_ids = existing_ids - processed_ids

        for option in AnswerOption.objects.filter(
            id__in=remove_ids,
            question=question,
        ):

            # --------------------------------------
            # Student answers mavjudmi?
            # --------------------------------------

            used = option.studentselectedoption_set.exists()

            if used:

                # Statistikalarni buzmaslik uchun
                # o'chirmaymiz.
                continue

            option.delete()



    @staticmethod
    def save_from_request(question, request):

        # Eski optionlarni o'chirish
        question.options.all().delete()

        # Option kerak bo'lmaydigan savollar
        if question.question_type in [
            "essay",
            "short_text",
            "code",
        ]:
            return

        index = 1

        while True:

            option = request.POST.get(
                f"option_{index}"
            )

            if option is None:
                break

            option = option.strip()

            if option:

                AnswerOption.objects.create(

                    question=question,

                    text=option,

                    is_correct=(
                        request.POST.get(
                            f"correct_{index}"
                        ) == "on"
                    )

                )

            index += 1








    # ==========================================================
    # VALIDATION
    # ==========================================================

    @staticmethod
    def validate(question, request):

        option_texts = []

        correct_count = 0

        index = 1

        while True:

            option_key = f"option_{index}"

            if option_key not in request.POST:
                break

            text = request.POST.get(
                option_key,
                ""
            ).strip()

            if text:

                option_texts.append(text)

            if request.POST.get(
                f"correct_{index}"
            ):

                correct_count += 1

            index += 1

        # -------------------------------------
        # Minimum Option Count
        # -------------------------------------

        if question.question_type in [

            "single",

            "multiple",

            "true_false",

        ]:

            if len(option_texts) < 2:

                raise ValidationError(

                    "Kamida 2 ta variant bo'lishi kerak."

                )

        # -------------------------------------
        # Duplicate Option
        # -------------------------------------

        normalized = [

            x.lower()

            for x in option_texts

        ]

        if len(normalized) != len(set(normalized)):

            raise ValidationError(

                "Bir xil variantni ikki marta kiritish mumkin emas."

            )

        # -------------------------------------
        # Correct Answer
        # -------------------------------------

        if question.question_type == "single":

            if correct_count != 1:

                raise ValidationError(

                    "Single Choice uchun aynan bitta to'g'ri javob bo'lishi kerak."

                )

        elif question.question_type == "true_false":

            if correct_count != 1:

                raise ValidationError(

                    "True/False uchun aynan bitta to'g'ri javob bo'lishi kerak."

                )

        elif question.question_type == "multiple":

            if correct_count < 1:

                raise ValidationError(

                    "Multiple Choice uchun kamida bitta to'g'ri javob bo'lishi kerak."

                )