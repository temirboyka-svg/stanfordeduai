from django.urls import path
from main.views.teacher_views import (
    teacher_dashboard,
    teacher_questions,
    teacher_answer_question,
    teacher_courses,
    teacher_course_detail,
    teacher_course_edit,
    start_ranking_reward_campaign,
    teacher_rewards,
    teacher_penalties,
    teacher_lesson_add,
    teacher_lesson_edit,
    teacher_lesson_delete,
    teacher_lesson_quizzes,
    teacher_enrollments,
    teacher_students,
    teacher_transfer_student,
    teacher_remove_student_from_course,
    approve_enrollment,
    reject_enrollment,
    teacher_quizzes,
    teacher_quiz_add,
    teacher_quiz_edit,
    teacher_quiz_delete,
    teacher_quiz_questions,
    teacher_question_add,
    teacher_question_edit,
    teacher_question_delete,
    teacher_question_options,
    teacher_option_add,
    teacher_option_edit,
    teacher_option_delete,
)
from main.views.assignment_views import (
    teacher_lesson_assignments,
    teacher_assignment_add,
    teacher_assignment_edit,
    teacher_assignment_delete,
    teacher_submissions,
    teacher_check_submission,
    teacher_submission_delete,
    teacher_materials,
    teacher_material_add,
    teacher_material_edit,
    teacher_material_delete,
)
from main.views.analytics_views import (
    teacher_statistics,
    teacher_statistics_export,
)
from main.views.library_views import (
    teacher_ebooks,
    teacher_ebook_add,
    teacher_ebook_edit,
    teacher_ebook_delete,
)
from main.views.schedule_views import schedule_list, schedule_add, schedule_edit, schedule_delete, schedule_generate
from main.views.exam_views import (
    teacher_course_exams,
    teacher_exam_add,
    teacher_exam_edit,
    teacher_exam_delete,
    teacher_exam_grant_class,
    teacher_exam_revoke_class,
)
from main.views.project_views import (
    teacher_course_projects,
    teacher_project_add,
    teacher_project_edit,
    teacher_project_delete,
    teacher_project_grant_class,
    teacher_project_revoke_class,
    teacher_project_submissions,
    teacher_grade_project_submission,
)

urlpatterns = [
    path('teacher-dashboard/schedule/', schedule_list, name='teacher_schedule'),
    path('teacher-dashboard/', teacher_dashboard, name='teacher_dashboard'),
    path('teacher-dashboard/questions/', teacher_questions, name='teacher_questions'),
    path('teacher-dashboard/question/<int:id>/answer/', teacher_answer_question, name='teacher_answer_question'),
    path('teacher-dashboard/courses/', teacher_courses, name='teacher_courses'),
    path('teacher-dashboard/course/<int:id>/', teacher_course_detail, name='teacher_course_detail'),
    path('teacher-dashboard/course/<int:id>/edit/', teacher_course_edit, name='teacher_course_edit'),
    path(
        'teacher-dashboard/course/<int:course_id>/exams/',
        teacher_course_exams,
        name='teacher_course_exams',
    ),
    path(
        'teacher-dashboard/course/<int:course_id>/projects/',
        teacher_course_projects,
        name='teacher_course_projects',
    ),
    path(
        'teacher-dashboard/course/<int:course_id>/project/add/',
        teacher_project_add,
        name='teacher_project_add',
    ),
    path(
        'teacher-dashboard/project/<int:project_id>/edit/',
        teacher_project_edit,
        name='teacher_project_edit',
    ),
    path(
        'teacher-dashboard/project/<int:project_id>/delete/',
        teacher_project_delete,
        name='teacher_project_delete',
    ),
    path(
        'teacher-dashboard/project/<int:project_id>/grant-class/',
        teacher_project_grant_class,
        name='teacher_project_grant_class',
    ),
    path(
        'teacher-dashboard/project/<int:project_id>/revoke-class/<int:permission_id>/',
        teacher_project_revoke_class,
        name='teacher_project_revoke_class',
    ),
    path(
        'teacher-dashboard/project/<int:project_id>/submissions/',
        teacher_project_submissions,
        name='teacher_project_submissions',
    ),
    path(
        'teacher-dashboard/project-submission/<int:submission_id>/grade/',
        teacher_grade_project_submission,
        name='teacher_grade_project_submission',
    ),
    path(
        'teacher-dashboard/course/<int:course_id>/exam/add/',
        teacher_exam_add,
        name='teacher_exam_add',
    ),
    path(
        'teacher-dashboard/exam/<int:exam_id>/edit/',
        teacher_exam_edit,
        name='teacher_exam_edit',
    ),
    path(
        'teacher-dashboard/exam/<int:exam_id>/delete/',
        teacher_exam_delete,
        name='teacher_exam_delete',
    ),
    path(
        'teacher-dashboard/exam/<int:exam_id>/grant-class/',
        teacher_exam_grant_class,
        name='teacher_exam_grant_class',
    ),
    path(
        'teacher-dashboard/exam/<int:exam_id>/revoke-class/<int:permission_id>/',
        teacher_exam_revoke_class,
        name='teacher_exam_revoke_class',
    ),
    path('teacher-dashboard/course/<int:course_id>/ranking-reward/start/', start_ranking_reward_campaign, name='start_ranking_reward_campaign'),
    path('teacher-dashboard/rewards/', teacher_rewards, name='teacher_rewards'),
    path('teacher-dashboard/penalties/', teacher_penalties, name='teacher_penalties'),

    # Lessons
    path('teacher-dashboard/course/<int:course_id>/lesson/add/', teacher_lesson_add, name='teacher_lesson_add'),
    path('teacher-dashboard/lesson/<int:id>/edit/', teacher_lesson_edit, name='teacher_lesson_edit'),
    path('teacher-dashboard/lesson/<int:id>/delete/', teacher_lesson_delete, name='teacher_lesson_delete'),
    path('teacher-dashboard/lesson/<int:id>/quizzes/', teacher_lesson_quizzes, name='teacher_lesson_quizzes'),
    path('teacher-dashboard/lesson/<int:id>/assignments/', teacher_lesson_assignments, name='teacher_lesson_assignments'),


    # Assignments
    path('teacher-dashboard/lesson/<int:lesson_id>/assignment/add/', teacher_assignment_add, name='teacher_assignment_add'),
    path('teacher-dashboard/assignment/<int:id>/edit/', teacher_assignment_edit, name='teacher_assignment_edit'),
    path('teacher-dashboard/assignment/<int:id>/delete/', teacher_assignment_delete, name='teacher_assignment_delete'),

    # Submissions
    path('teacher-dashboard/submissions/', teacher_submissions, name='teacher_submissions'),
    path('teacher-dashboard/submission/<int:id>/', teacher_check_submission, name='teacher_check_submission'),
    path('teacher-dashboard/submission/<int:id>/delete/', teacher_submission_delete, name='teacher_submission_delete'),

    # Materials
    path('teacher-dashboard/materials/<int:lesson_id>/', teacher_materials, name='teacher_materials'),
    path('teacher-dashboard/materials/add/<int:lesson_id>/', teacher_material_add, name='teacher_material_add'),
    path('teacher-dashboard/materials/edit/<int:material_id>/', teacher_material_edit, name='teacher_material_edit'),
    path('teacher-dashboard/materials/delete/<int:material_id>/', teacher_material_delete, name='teacher_material_delete'),

    # Enrollments
    path('teacher-dashboard/enrollments/', teacher_enrollments, name='teacher_enrollments'),
    path('teacher-dashboard/enrollment/<int:id>/approve/', approve_enrollment, name='approve_enrollment'),
    path('teacher-dashboard/enrollment/<int:id>/reject/', reject_enrollment, name='reject_enrollment'),

    # Students & Statistics
    path('teacher-dashboard/students/', teacher_students, name='teacher_students'),
    path(
        'teacher-dashboard/student-enrollment/<int:enrollment_id>/transfer/',
        teacher_transfer_student,
        name='teacher_transfer_student',
    ),
    path(
        'teacher-dashboard/student-enrollment/<int:enrollment_id>/remove/',
        teacher_remove_student_from_course,
        name='teacher_remove_student_from_course',
    ),
    path('teacher-dashboard/library/', teacher_ebooks, name='teacher_ebooks'),
    path('teacher-dashboard/library/add/', teacher_ebook_add, name='teacher_ebook_add'),
    path('teacher-dashboard/library/<int:book_id>/edit/', teacher_ebook_edit, name='teacher_ebook_edit'),
    path('teacher-dashboard/library/<int:book_id>/delete/', teacher_ebook_delete, name='teacher_ebook_delete'),
    path(
        'teacher-dashboard/statistics/export/',
        teacher_statistics_export,
        name='teacher_statistics_export',
    ),
    path('teacher-dashboard/statistics/', teacher_statistics, name='teacher_statistics'),

    # Quizzes
    path('teacher-dashboard/lesson/<int:lesson_id>/quizzes/', teacher_quizzes, name='teacher_quizzes'),
    path('teacher-dashboard/lesson/<int:lesson_id>/quiz/add/', teacher_quiz_add, name='teacher_quiz_add'),
    path('teacher-dashboard/quiz/<int:quiz_id>/edit/', teacher_quiz_edit, name='teacher_quiz_edit'),
    path('teacher-dashboard/quiz/<int:quiz_id>/delete/', teacher_quiz_delete, name='teacher_quiz_delete'),
    path('teacher-dashboard/quiz/<int:quiz_id>/questions/', teacher_quiz_questions, name='teacher_quiz_questions'),

    # Quiz Questions
    path('teacher-dashboard/quiz/<int:quiz_id>/question/add/', teacher_question_add, name='teacher_question_add'),
    path('teacher-dashboard/question/<int:id>/edit/', teacher_question_edit, name='teacher_question_edit'),
    path('teacher-dashboard/question/<int:id>/delete/', teacher_question_delete, name='teacher_question_delete'),

    # Answer Options
    path('teacher-dashboard/question/<int:question_id>/options/', teacher_question_options, name='teacher_question_options'),
    path('teacher-dashboard/question/<int:question_id>/option/add/', teacher_option_add, name='teacher_option_add'),
    path('teacher-dashboard/option/<int:id>/edit/', teacher_option_edit, name='teacher_option_edit'),
    path('teacher-dashboard/option/<int:id>/delete/', teacher_option_delete, name='teacher_option_delete'),
]
