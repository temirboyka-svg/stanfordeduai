from django.contrib.auth.decorators import login_required
from quiz.views.admin import admin_required
from quiz.services.quiz_service import QuizService
from main.models import Lesson
import json
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)

from .models import (
    Quiz,
    Question,
    AnswerOption,
)

from .forms import (
    QuizForm,
    QuestionForm,
    AnswerOptionForm,
)





# ==========================================
# QUIZ CRUD
# ==========================================

@login_required
def quiz_list(request):

    quizzes = Quiz.objects.select_related(
        "lesson"
    ).order_by("-id")

    return render(

        request,

        "quiz/quiz_list.html",

        {

            "quizzes": quizzes

        }

    )


@admin_required
def quiz_add(request, lesson_id=None):

    lesson = None

    if lesson_id:

        lesson = get_object_or_404(
            Lesson,
            pk=lesson_id
        )

    if request.method == "POST":

        form = QuizForm(
            request.POST,
            lesson=lesson
        )

        if form.is_valid():

            quiz = QuizService.create(
                form,
                lesson=lesson
            )

            return redirect(
                "quiz:question_list",
                quiz.id
            )

    else:

        if lesson:

            form = QuizForm(
                lesson=lesson
            )

        else:

            form = QuizForm()

    return render(

        request,

        "quiz/admin/quiz_form.html",

        {

            "title": "Create Quiz",

            "form": form,

            "lesson": lesson,

        }

    )


@login_required
def quiz_edit(request, pk):

    quiz = get_object_or_404(

        Quiz,

        pk=pk

    )

    if request.method == "POST":

        form = QuizForm(

            request.POST,

            instance=quiz

        )

        if form.is_valid():

            form.save()

            return redirect(
                "quiz_list"
            )

    else:

        form = QuizForm(
            instance=quiz
        )

    return render(

        request,

        "quiz/quiz_form.html",

        {

            "title": "Edit Quiz",

            "form": form,

            "quiz": quiz

        }

    )


@login_required
def quiz_delete(request, pk):

    quiz = get_object_or_404(

        Quiz,

        pk=pk

    )

    quiz.delete()

    return redirect(
        "quiz_list"
    )



# ==========================================
# QUESTION CRUD
# ==========================================

@login_required
def question_list(request, quiz_id):

    quiz = get_object_or_404(
        Quiz,
        id=quiz_id
    )

    questions = Question.objects.filter(
        quiz=quiz
    ).order_by(
        "order"
    )

    return render(

        request,

        "quiz/question_list.html",

        {

            "quiz": quiz,

            "questions": questions

        }

    )


@login_required
def question_add(request, quiz_id):

    quiz = get_object_or_404(
        Quiz,
        id=quiz_id
    )

    if request.method == "POST":

        form = QuestionForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            question = form.save(
                commit=False
            )

            question.quiz = quiz

            question.save()

            return redirect(

                "question_list",

                quiz.id

            )

    else:

        form = QuestionForm(

            initial={

                "quiz": quiz

            }

        )

    return render(

        request,

        "quiz/question_form.html",

        {

            "title": "Create Question",

            "quiz": quiz,

            "form": form

        }

    )


@login_required
def question_edit(request, pk):

    question = get_object_or_404(

        Question,

        id=pk

    )

    if request.method == "POST":

        form = QuestionForm(

            request.POST,

            request.FILES,

            instance=question

        )

        if form.is_valid():

            form.save()

            return redirect(

                "question_list",

                question.quiz.id

            )

    else:

        form = QuestionForm(

            instance=question

        )

        options = [
            {
                "text": option.text,
                "correct": option.is_correct,
            }
            for option in question.options.order_by("order")
        ]


    return render(

        request,

        "quiz/question_form.html",

        {

            "title": "Edit Question",

            "quiz": question.quiz,

            "question": question,

            "form": form,
            
            "options": options,

        }

    )


@login_required
def question_delete(request, pk):

    question = get_object_or_404(

        Question,

        id=pk

    )

    quiz_id = question.quiz.id

    question.delete()

    return redirect(

        "question_list",

        quiz_id

    )





# ==========================================
# ANSWER OPTION CRUD
# ==========================================

@login_required
def option_add(request, question_id):

    question = get_object_or_404(
        Question,
        id=question_id
    )

    if request.method == "POST":

        form = AnswerOptionForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            option = form.save(
                commit=False
            )

            option.question = question

            option.save()

            return redirect(
                "question_edit",
                question.id
            )

    else:

        form = AnswerOptionForm()

    return render(

        request,

        "quiz/option_form.html",

        {

            "question": question,

            "form": form,

            "title": "Add Option"

        }

    )


@login_required
def option_edit(request, pk):

    option = get_object_or_404(
        AnswerOption,
        id=pk
    )

    if request.method == "POST":

        form = AnswerOptionForm(
            request.POST,
            request.FILES,
            instance=option
        )

        if form.is_valid():

            form.save()

            return redirect(
                "question_edit",
                option.question.id
            )

    else:

        form = AnswerOptionForm(
            instance=option
        )

    return render(

        request,

        "quiz/option_form.html",

        {

            "title": "Edit Option",

            "question": option.question,

            "form": form,

            "option": option

        }

    )


@login_required
def option_delete(request, pk):

    option = get_object_or_404(
        AnswerOption,
        id=pk
    )

    question_id = option.question.id

    option.delete()

    return redirect(
        "question_edit",
        question_id
    )






