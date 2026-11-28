from django.urls import path
from main.views.student_views import (
    student_dashboard,
    student_courses,
    student_assignments,
)
from main.views.certificate_views import student_certificates

urlpatterns = [
    path('student-dashboard/', student_dashboard, name='student_dashboard'),
    path('student/courses/', student_courses, name='student_courses'),
    path('student/assignments/', student_assignments, name='student_assignments'),
    path('student/certificates/', student_certificates, name='student_certificates'),
]
