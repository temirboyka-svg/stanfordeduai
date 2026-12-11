from django.urls import path
from main.views.admin_views import (
    admin_dashboard,
    admin_penalties,
    students_list, student_add, student_edit, student_delete,
    student_profile, student_import, students_export, student_password_reset,
    mentors_list, mentor_add, mentor_edit, mentor_delete,
    users_list, user_role_edit,
    settings_view, toggle_theme,
    questions_list,
    admin_course_requests, admin_enrollment_approve, admin_enrollment_reject,
)
from main.views.mentor_views import mentor_students
from main.views.course_views import (
    courses_list, course_add, course_edit, course_delete, admin_course_detail,
)
from main.views.lesson_views import (
    lessons_list, lesson_add, lesson_edit, lesson_delete,
)
from main.views.assignment_views import (
    assignments_list, assignment_add, assignment_edit, assignment_delete,
    admin_lesson_assignments,
    materials_list, material_add, material_edit, material_delete,
    admin_lesson_materials,
)
from main.views.analytics_views import (
    ai_statistics, course_ratings, lesson_ratings, mentor_ratings, results_list,
)
from main.views.auth_views import profile_edit, change_password
from main.views.library_views import (
    admin_ebooks,
    admin_ebook_add,
    admin_ebook_edit,
    admin_ebook_delete,
)
from main.views.schedule_views import schedule_list, schedule_add, schedule_edit, schedule_delete, schedule_generate

urlpatterns = [
    path('admin-dashboard/schedule/', schedule_list, name='admin_schedule'),
    path('schedule/', schedule_list, name='schedule_list'),
    path('admin-dashboard/schedule/add/', schedule_add, name='schedule_add'),
    path('admin-dashboard/schedule/<int:schedule_id>/edit/', schedule_edit, name='schedule_edit'),
    path('admin-dashboard/schedule/<int:schedule_id>/delete/', schedule_delete, name='schedule_delete'),
    path('admin-dashboard/schedule/generate/', schedule_generate, name='schedule_generate'),
    path('admin-dashboard/', admin_dashboard, name='admin_dashboard'),
    path('admin-dashboard/penalties/', admin_penalties, name='admin_penalties'),

    # Students
    path('admin-dashboard/students/', students_list, name='students_list'),
    path('admin-dashboard/students/export/', students_export, name='students_export'),
    path('admin-dashboard/students/add/', student_add, name='student_add'),
    path('admin-dashboard/students/edit/<int:id>/', student_edit, name='student_edit'),
    path('admin-dashboard/students/delete/<int:id>/', student_delete, name='student_delete'),
    path('admin-dashboard/students/<int:id>/password/', student_password_reset, name='student_password_reset'),
    path('admin-dashboard/students/<int:id>/', student_profile, name='admin_student_profile'),
    path('admin-dashboard/students/import/', student_import, name='student_import'),

    # Mentors
    path('admin-dashboard/mentors/', mentors_list, name='mentors_list'),
    path('admin-dashboard/mentors/add/', mentor_add, name='mentor_add'),
    path('admin-dashboard/mentors/edit/<int:id>/', mentor_edit, name='mentor_edit'),
    path('admin-dashboard/mentors/delete/<int:id>/', mentor_delete, name='mentor_delete'),
    path('admin-dashboard/mentor-students/', mentor_students, name='mentor_students'),

    # Courses
    path('admin-dashboard/courses/', courses_list, name='courses_list'),
    path('admin-panel/course/<int:course_id>/', admin_course_detail, name='admin_course_detail'),
    path('admin-dashboard/courses/add/', course_add, name='course_add'),
    path('admin-dashboard/courses/edit/<int:id>/', course_edit, name='course_edit'),
    path('admin-dashboard/courses/delete/<int:id>/', course_delete, name='course_delete'),

    # Lessons
    path('admin-dashboard/lessons/', lessons_list, name='lessons_list'),
    path('admin-dashboard/lessons/add/', lesson_add, name='lesson_add'),
    path('admin-dashboard/lessons/add/<int:course_id>/', lesson_add, name='lesson_add_course'),
    path('admin-dashboard/lessons/edit/<int:id>/', lesson_edit, name='lesson_edit'),
    path('admin-dashboard/lessons/delete/<int:id>/', lesson_delete, name='lesson_delete'),
    path('admin-dashboard/lesson/<int:lesson_id>/assignments/', admin_lesson_assignments, name='admin_lesson_assignments'),
    path('admin-dashboard/lesson/<int:lesson_id>/materials/', admin_lesson_materials, name='admin_lesson_materials'),

    # Assignments
    path('admin-dashboard/assignments/', assignments_list, name='assignments_list'),
    path('admin-dashboard/assignments/add/', assignment_add, name='assignment_add'),
    path('admin-dashboard/assignments/add/<int:lesson_id>/', assignment_add, name='assignment_add_lesson'),
    path('admin-dashboard/assignments/edit/<int:id>/', assignment_edit, name='assignment_edit'),
    path('admin-dashboard/assignments/delete/<int:id>/', assignment_delete, name='assignment_delete'),

    # Materials
    path('admin-dashboard/materials/', materials_list, name='materials_list'),
    path('admin-dashboard/materials/add/', material_add, name='material_add'),
    path('admin-dashboard/materials/add/<int:lesson_id>/', material_add, name='material_add_lesson'),
    path('admin-dashboard/materials/edit/<int:material_id>/', material_edit, name='material_edit'),
    path('admin-dashboard/materials/delete/<int:material_id>/', material_delete, name='material_delete'),

    # E-book library
    path('admin-dashboard/library/ebooks/', admin_ebooks, name='admin_ebooks'),
    path('admin-dashboard/library/ebooks/add/', admin_ebook_add, name='admin_ebook_add'),
    path('admin-dashboard/library/ebooks/<int:book_id>/edit/', admin_ebook_edit, name='admin_ebook_edit'),
    path('admin-dashboard/library/ebooks/<int:book_id>/delete/', admin_ebook_delete, name='admin_ebook_delete'),

    # Questions & Results
    path('admin-dashboard/questions/', questions_list, name='questions_list'),
    path('admin-dashboard/results/', results_list, name='results_list'),

    # Analytics
    path('admin-dashboard/ai-statistics/', ai_statistics, name='ai_statistics'),
    path('admin-dashboard/course-ratings/', course_ratings, name='course_ratings'),
    path('admin-dashboard/lesson-ratings/', lesson_ratings, name='lesson_ratings'),
    path('admin-dashboard/mentor-ratings/', mentor_ratings, name='mentor_ratings'),

    # Users & Roles
    path('admin-dashboard/users/', users_list, name='users_list'),
    path('admin-dashboard/user-role/<int:id>/', user_role_edit, name='user_role_edit'),

    # Settings
    path('admin-dashboard/settings/', settings_view, name='settings'),
    path('admin-dashboard/settings/profile/', profile_edit, name='profile_edit'),
    path('admin-dashboard/settings/change-password/', change_password, name='change_password'),
    path('admin-dashboard/settings/toggle-theme/', toggle_theme, name='toggle_theme'),

    # Course requests
    path('admin-dashboard/course-requests/', admin_course_requests, name='admin_course_requests'),
    path('admin-dashboard/course-request/<int:id>/approve/', admin_enrollment_approve, name='admin_enrollment_approve'),
    path('admin-dashboard/course-request/<int:id>/reject/', admin_enrollment_reject, name='admin_enrollment_reject'),
]
