from django.urls import path

from quiz.views import admin,student,teacher
from quiz.views.ai_generation import generate_ai_question

app_name = "quiz"

urlpatterns = [

    # Quiz
    path(
        "",
        admin.quiz_list,
        name="quiz_list"
    ),

    path(
        "add/",
        admin.quiz_add,
        name="quiz_add",
    ),

    path(
        "add/<int:lesson_id>/",
        admin.quiz_add,
        name="quiz_add_for_lesson",
    ),
    

    path(
        "<int:pk>/edit/",
        admin.quiz_edit,
        name="quiz_edit"
    ),

    path(
        "<int:pk>/delete/",
        admin.quiz_delete,
        name="quiz_delete"
    ),

    # Questions
    path(
        "<int:quiz_id>/questions/",
        admin.question_list,
        name="question_list"
    ),

    path(
        "<int:quiz_id>/questions/add/",
        admin.question_add,
        name="question_add"
    ),

    path(
        "<int:quiz_id>/questions/generate-ai/",
        generate_ai_question,
        name="generate_ai_question",
    ),

    path(
        "question/<int:pk>/edit/",
        admin.question_edit,
        name="question_edit"
    ),

    path(
        "question/<int:pk>/delete/",
        admin.question_delete,
        name="question_delete"
    ),

    # Options


    path(
        "question/<int:question_id>/options/",
        admin.option_list,
        name="option_list",
    ),
    

    path(
        "question/<int:question_id>/option/add/",
        admin.option_add,
        name="option_add"
    ),

    path(
        "option/<int:pk>/edit/",
        admin.option_edit,
        name="option_edit"
    ),

    path(
        "option/<int:pk>/delete/",
        admin.option_delete,
        name="option_delete"
    ),


    path(
        "preview/<int:quiz_id>/",
        admin.quiz_preview,
        name="quiz_preview",
    ),

# Teacher Quiz
    path(
        "quiz/<int:quiz_id>/questions/",
        teacher.teacher_question_list,
        name="teacher_question_list",
    ),

    path(
        "quiz/<int:quiz_id>/question/add/",
        teacher.teacher_question_add,
        name="teacher_question_add",
    ),

    path(
        "question/<int:id>/edit/",
        teacher.teacher_question_edit,
        name="teacher_question_edit",
    ),

    path(
        "question/<int:id>/delete/",
        teacher.teacher_question_delete,
        name="teacher_question_delete",
    ),

    path(
        "lesson/<int:lesson_id>/quiz/add/",
        teacher.teacher_quiz_add,
        name="teacher_quiz_add",
    ),

    path(
        "quiz/<int:id>/edit/",
        teacher.teacher_quiz_edit,
        name="teacher_quiz_edit",
    ),

    path(
        "quiz/<int:id>/delete/",
        teacher.teacher_quiz_delete,
        name="teacher_quiz_delete",
    ),


    # Student Quiz

    path(
        "play/<int:quiz_id>/",
        student.quiz_start,
        name="quiz_start",
    ),

    path(
        "attempt/<int:attempt_id>/",
        student.quiz_play,
        name="quiz_play",
    ),

    path(
        "attempt/<int:attempt_id>/finish/",
        student.quiz_finish,
        name="quiz_finish",
    ),


path(
    "api/save-answer/",
    student.save_answer_api,
    name="save_answer_api",
),



path(
    "attempt/<int:attempt_id>/review/",
    student.quiz_review,
    name="quiz_review",
),



path(

    "lesson/<int:lesson_id>/",

    admin.quiz_by_lesson,

    name="quiz_by_lesson",

),




    


]