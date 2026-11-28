from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages

from main.permissions import teacher_or_superuser_required, owns_course_or_superuser

from quiz.models import Quiz, Question
from quiz.forms import QuizForm, QuestionForm

from main.models import Lesson


@teacher_or_superuser_required
def teacher_quiz_add(request, lesson_id):

    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect("dashboard")

    if request.method == "POST":
        form = QuizForm(request.POST)
        if form.is_valid():
            quiz = form.save(commit=False)
            quiz.lesson = lesson
            quiz.save()
            messages.success(request, "Quiz muvaffaqiyatli yaratildi.")
            return redirect("teacher_quizzes", lesson.id)
    else:
        form = QuizForm()

    return render(
        request,
        "teacher_panel/test_add.html",
        {"lesson": lesson, "form": form},
    )


@teacher_or_superuser_required
def teacher_quiz_edit(request, id):

    quiz = get_object_or_404(Quiz, id=id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect("dashboard")

    if request.method == "POST":
        form = QuizForm(request.POST, instance=quiz)
        if form.is_valid():
            form.save()
            messages.success(request, "Quiz yangilandi.")
            return redirect("teacher_quizzes", quiz.lesson.id)
    else:
        form = QuizForm(instance=quiz)

    return render(
        request,
        "teacher_panel/test_edit.html",
        {"quiz": quiz, "form": form},
    )


@teacher_or_superuser_required
def teacher_quiz_delete(request, id):

    quiz = get_object_or_404(Quiz, id=id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect("dashboard")

    lesson_id = quiz.lesson.id

    if request.method == "POST":
        quiz.delete()
        messages.success(request, "Quiz o'chirildi.")
        return redirect("teacher_quizzes", lesson_id)

    return render(
        request,
        "teacher_panel/test_delete.html",
        {"quiz": quiz},
    )


@teacher_or_superuser_required
def teacher_question_list(request, quiz_id):

    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect("dashboard")

    questions = Question.objects.filter(quiz=quiz).order_by("order")

    return render(
        request,
        "teacher_panel/questions.html",
        {"quiz": quiz, "questions": questions},
    )


@teacher_or_superuser_required
def teacher_question_add(request, quiz_id):

    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect("dashboard")

    if request.method == "POST":
        form = QuestionForm(request.POST, request.FILES)
        if form.is_valid():
            question = form.save(commit=False)
            question.quiz = quiz
            question.save()
            messages.success(request, "Savol qo'shildi.")
            return redirect("quiz:teacher_question_list", quiz.id)
    else:
        form = QuestionForm()

    return render(
        request,
        "teacher_panel/question_add.html",
        {"quiz": quiz, "form": form},
    )


@teacher_or_superuser_required
def teacher_question_edit(request, id):

    question = get_object_or_404(Question, id=id)
    if not owns_course_or_superuser(request.user, question.quiz.lesson.course):
        return redirect("dashboard")

    if request.method == "POST":
        form = QuestionForm(request.POST, request.FILES, instance=question)
        if form.is_valid():
            form.save()
            messages.success(request, "Savol yangilandi.")
            return redirect("quiz:teacher_question_list", question.quiz.id)
    else:
        form = QuestionForm(instance=question)

    return render(
        request,
        "teacher_panel/question_edit.html",
        {"question": question, "form": form},
    )


@teacher_or_superuser_required
def teacher_question_delete(request, id):

    question = get_object_or_404(Question, id=id)
    if not owns_course_or_superuser(request.user, question.quiz.lesson.course):
        return redirect("dashboard")

    quiz_id = question.quiz.id
    question.delete()
    messages.success(request, "Savol o'chirildi.")

    return redirect("quiz:teacher_question_list", quiz_id)
