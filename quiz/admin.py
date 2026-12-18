from django.contrib import admin

from .models import (
    Quiz,
    Question,
    AnswerOption,
    QuizAttempt,
    StudentAnswer,
    StudentSelectedOption,
)


class AnswerOptionInline(admin.TabularInline):

    model = AnswerOption

    extra = 1


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "title",
        "quiz",
        "question_type",
        "difficulty",
        "points",
        "is_active"
    )

    list_filter = (
        "question_type",
        "difficulty",
        "is_active"
    )

    search_fields = (
        "title",
    )

    ordering = (
        "quiz",
        "order"
    )

    inlines = [
        AnswerOptionInline
    ]


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):

    readonly_fields = ("time_limit",)

    list_display = (
        "id",
        "title",
        "lesson",
        "passing_score",
        "time_limit",
        "is_active"
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "title",
    )



@admin.register(StudentAnswer)
class StudentAnswerAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "attempt",
        "question",
        "is_correct",
        "score",
    )

    list_filter = (
        "is_correct",
    )





@admin.register(StudentSelectedOption)
class StudentSelectedOptionAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "answer",
        "option",
    )