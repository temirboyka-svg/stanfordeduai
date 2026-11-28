from django.contrib.auth.decorators import login_required
from quiz.services.answer_option_service import AnswerOptionService
from django.db.models import Prefetch

from django.contrib import messages
from django.core.exceptions import ValidationError


from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)

from quiz.models import (
    Quiz,
    Question,
    AnswerOption,
)

from quiz.forms import (
    QuizForm,
    QuestionForm,
    AnswerOptionForm,
)

from quiz.services.quiz_service import QuizService
from quiz.services.question_service import QuestionService
from quiz.services.answer_service import AnswerService

from main.models import Lesson






# ==========================================
# ADMIN PERMISSION
# ==========================================

def admin_required(view):

    @login_required
    def wrapper(request, *args, **kwargs):

        if not request.user.is_superuser:
            return redirect("/")

        return view(request, *args, **kwargs)

    return wrapper


# ==========================================
# QUIZ LIST
# ==========================================

@admin_required
def quiz_list(request):

    quizzes = Quiz.objects.select_related(
        "lesson"
    ).order_by("-id")

    return render(

        request,

        "quiz/admin/quiz_list.html",

        {

            "quizzes": quizzes

        }

    )


# ==========================================
# CREATE QUIZ
# ==========================================

@admin_required
def quiz_add(request, lesson_id=None):

    lesson = None

    if lesson_id:

        lesson = get_object_or_404(
            Lesson,
            pk=lesson_id
        )

    if request.method == "POST":

        form = QuizForm(request.POST)

        if form.is_valid():

            quiz = form.save(commit=False)

            if lesson:

                quiz.lesson = lesson

            quiz.save()

            return redirect(
                "quiz:question_list",
                quiz.id
            )

    else:

        if lesson:

            form = QuizForm(
                initial={
                    "lesson": lesson
                }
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


# ==========================================
# EDIT QUIZ
# ==========================================

@admin_required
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

            QuizService.update(form)

            return redirect(
                "quiz:quiz_list"
            )

    else:

        form = QuizForm(
            instance=quiz
        )

    return render(

        request,

        "quiz/admin/quiz_form.html",

        {

            "title": "Edit Quiz",

            "quiz": quiz,

            "form": form

        }

    )


# ==========================================
# DELETE QUIZ
# ==========================================

@admin_required
def quiz_delete(request, pk):

    quiz = get_object_or_404(
        Quiz,
        pk=pk
    )

    QuizService.delete(
        quiz
    )

    return redirect(
        "quiz:quiz_list"
    )


# ==========================================
# QUESTION LIST
# ==========================================

@admin_required
def question_list(request, quiz_id):

    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id
    )

    questions = quiz.questions.all().order_by(
        "order"
    )

    return render(

        request,

        "quiz/admin/question_list.html",

        {

            "quiz": quiz,

            "questions": questions

        }

    )


# ==========================================
# CREATE QUESTION
# ==========================================

@admin_required
def question_add(request, quiz_id):

    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id
    )

    if request.method == "POST":

        form = QuestionForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            question = QuestionService.create(
                form,
                quiz
            )

            index = 1

            AnswerOptionService.save_from_request(
                question,
                request
            )

            return redirect(
                "quiz:question_list",
                quiz.id
            )

    else:

        form = QuestionForm()

    return render(

        request,

        "quiz/admin/question_form.html",

        {

            "title": "Create Question",

            "quiz": quiz,

            "form": form

        }

    )


# ==========================================
# EDIT QUESTION
# ==========================================

@admin_required
def question_edit(request, pk):

    question = get_object_or_404(
        Question,
        pk=pk
    )

    if request.method == "POST":

        form = QuestionForm(
            request.POST,
            request.FILES,
            instance=question
        )

        if form.is_valid():

            try:

                question = QuestionService.update(form)

                AnswerOptionService.sync(
                    question,
                    request,
                )

                messages.success(
                    request,
                    "Savol muvaffaqiyatli saqlandi."
                )

                return redirect(
                    "quiz:question_list",
                    question.quiz.id,
                )

            except ValidationError as e:

                form.add_error(
                    None,
                    e.message,
                )


            except Exception as e:

                # Kutilmagan xato
                form.add_error(
                    None,
                    str(e)
                )


    else:

        form = QuestionForm(
            instance=question
        )



    return render(

        request,

        "quiz/admin/question_form.html",

        {

            "title": "Edit Question",

            "quiz": question.quiz,

            "question": question,

            "form": form,



        }

    )


# ==========================================
# DELETE QUESTION
# ==========================================

@admin_required
def question_delete(request, pk):

    question = get_object_or_404(
        Question,
        pk=pk
    )

    quiz_id = question.quiz.id

    QuestionService.delete(
        question
    )

    return redirect(
        "quiz:question_list",
        quiz_id
    )

# ==========================================
# OPTION LIST
# ==========================================

@admin_required
def option_list(request, question_id):

    question = get_object_or_404(
        Question,
        pk=question_id
    )

    options = question.options.all().order_by(
        "order"
    )

    return render(

        request,

        "quiz/admin/option_list.html",

        {

            "question": question,

            "quiz": question.quiz,

            "options": options

        }

    )


# ==========================================
# CREATE OPTION
# ==========================================

@admin_required
def option_add(request, question_id):

    question = get_object_or_404(
        Question,
        pk=question_id
    )

    if request.method == "POST":

        form = AnswerOptionForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            AnswerService.create(
                form,
                question
            )

            return redirect(
                "quiz:option_list",
                question.id
            )

    else:

        form = AnswerOptionForm()

    return render(

        request,

        "quiz/admin/option_form.html",

        {

            "title": "Create Option",

            "question": question,

            "quiz": question.quiz,

            "form": form

        }

    )


# ==========================================
# EDIT OPTION
# ==========================================

@admin_required
def option_edit(request, pk):

    option = get_object_or_404(
        AnswerOption,
        pk=pk
    )

    if request.method == "POST":

        form = AnswerOptionForm(
            request.POST,
            request.FILES,
            instance=option
        )

        if form.is_valid():

            AnswerService.update(
                form
            )

            return redirect(
                "quiz:option_list",
                option.question.id
            )

    else:

        form = AnswerOptionForm(
            instance=option
        )

    return render(

        request,

        "quiz/admin/option_form.html",

        {

            "title": "Edit Option",

            "question": option.question,

            "quiz": option.question.quiz,

            "option": option,

            "form": form

        }

    )


# ==========================================
# DELETE OPTION
# ==========================================

@admin_required
def option_delete(request, pk):

    option = get_object_or_404(
        AnswerOption,
        pk=pk
    )

    question_id = option.question.id

    AnswerService.delete(
        option
    )

    return redirect(
        "quiz:option_list",
        question_id
    )






@admin_required
def quiz_preview(request, quiz_id):

    quiz = get_object_or_404(
        Quiz.objects.prefetch_related(
            Prefetch(
                "questions",
                queryset=Question.objects.prefetch_related("options")
            )
        ),
        pk=quiz_id
    )

    questions = quiz.questions.filter(
        is_active=True
    ).order_by("order")

    return render(

        request,

        "quiz/admin/preview.html",

        {

            "quiz": quiz,

            "questions": questions,

        }

    )








@admin_required
def quiz_by_lesson(request, lesson_id):

    lesson = get_object_or_404(
        Lesson,
        pk=lesson_id
    )

    quiz = Quiz.objects.filter(
        lesson=lesson
    ).first()

    if quiz:

        return redirect(
            "quiz:question_list",
            quiz.id
        )

    return redirect(
        "quiz:quiz_add_for_lesson",
        lesson.id
    )