from django.urls import path
from main.views.auth_views import login_view
from main.views.core_views import home, contact_view, health_check
from main.views.library_views import library, ebook_detail
from main.views.analytics_views import leaderboard
from main.views.course_views import courses, course_detail, enroll_course
from main.views.lesson_views import python_course_view
from main.views.lesson_views import (
    lesson_detail_view,
    record_lesson_guide_progress_view,
    compiler_view,
    online_compiler_view,
    online_compiler_run_view,
    blockly_lab,
    html_compiler_view,
)
from main.views.question_views import chat_updates, serve_media, add_question
from main.views.mentor_views import add_answer, my_notifications
from main.views.certificate_views import certificate, certificate_verify
from main.views.exam_views import course_exam_attempt, course_exam_start
from main.views.project_views import course_project_detail, course_project_submit
from main.views.chatbot_views import chatbot
from main.views.assignment_views import (
    add_assignment_submission,
    add_assignment_reply,
    assignment_detail,
    assignment_image_upload,
    generate_ai_assignment,
)
from main.views.telegram_views import generate_telegram_token, telegram_test

urlpatterns = [
    path('', login_view, name='landing'),
    path('home/', home, name='home'),
    path('health/', health_check, name='health_check'),
    path('leaderboard/', leaderboard, name='leaderboard'),
    path('contact/', contact_view, name='contact'),
    path('library/', library, name='library'),
    path('library/books/<int:book_id>/', ebook_detail, name='ebook_detail'),
    path('certificate/', certificate, name='certificate'),
    path('certificate/<int:course_id>/', certificate, name='course_certificate'),
    path(
        'certificate/verify/<str:certificate_id>/',
        certificate_verify,
        name='certificate_verify',
    ),
    path('chatbot/', chatbot, name='chatbot'),

    # Courses
    path('courses/', courses, name='courses'),
    path('course/<int:course_id>/', course_detail, name='course_detail'),
    path('python-course/', python_course_view, name='python_course'),
    path('course/<int:id>/enroll/', enroll_course, name='enroll_course'),
    path('course-exam/<int:exam_id>/start/', course_exam_start, name='course_exam_start'),
    path('course-exam/attempt/<int:attempt_id>/', course_exam_attempt, name='course_exam_attempt'),
    path('course-project/<int:project_id>/', course_project_detail, name='course_project_detail'),
    path('course-project/<int:project_id>/submit/', course_project_submit, name='course_project_submit'),

    # Lessons
    path('lesson/<int:lesson_id>/', lesson_detail_view, name='lesson_detail'),
    path(
        'lesson/<int:lesson_id>/guide-progress/',
        record_lesson_guide_progress_view,
        name='record_lesson_guide_progress',
    ),
    path('chat-updates/<int:lesson_id>/', chat_updates, name='chat_updates'),

    # Compilers
    path('compiler/', compiler_view, name='compiler'),
    path('online-compiler/<str:language>/run/', online_compiler_run_view, name='online_compiler_run'),
    path('online-compiler/<str:language>/', online_compiler_view, name='online_compiler'),
    path('html-compiler/', html_compiler_view, name='html_compiler'),
    path('blockly-lab/', blockly_lab, name='blockly_lab'),

    # Q&A
    path('lesson/<int:lesson_id>/question/', add_question, name='add_question'),
    path('question/<int:question_id>/answer/', add_answer, name='add_answer'),
    path('notifications/', my_notifications, name='notifications'),

    # Assignments
    path(
        'assignment/generate-ai/',
        generate_ai_assignment,
        name='generate_ai_assignment',
    ),
    path(
        'assignment/upload-image/',
        assignment_image_upload,
        name='assignment_image_upload',
    ),
    path('assignment/<int:assignment_id>/submit/', add_assignment_submission, name='add_assignment_submission'),
    path('assignment/<int:assignment_id>/', assignment_detail, name='assignment_detail'),
    path('submission/<int:submission_id>/reply/', add_assignment_reply, name='add_assignment_reply'),

    # Telegram
    path('telegram/connect/', generate_telegram_token, name='generate_telegram_token'),
    path('telegram/test/', telegram_test, name='telegram_test'),
]
