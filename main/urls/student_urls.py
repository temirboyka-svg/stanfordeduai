from django.urls import path
from main.views.student_views import (
    student_dashboard,
    student_courses,
    student_assignments,
    student_available_courses,
    student_rewards,
    student_penalties,
)
from main.views.certificate_views import student_certificates
from main.views.schedule_views import student_schedule

urlpatterns = [
    path('student/courses/available/', student_available_courses, name='student_available_courses'),
    path('student/schedule/', student_schedule, name='student_schedule'),
    path('student-dashboard/', student_dashboard, name='student_dashboard'),
    path('student/rewards/', student_rewards, name='student_rewards'),
    path('student/penalties/', student_penalties, name='student_penalties'),
    path('student/courses/', student_courses, name='student_courses'),
    path('student/assignments/', student_assignments, name='student_assignments'),
    path('student/certificates/', student_certificates, name='student_certificates'),
]
