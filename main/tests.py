from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch

from main.models import Course, CourseEnrollment, UserProfile


class AdminStudentCountTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='test-password',
        )
        admin_profile, _ = UserProfile.objects.get_or_create(
            user=self.admin
        )
        admin_profile.role = 'admin'
        admin_profile.save()

        student = User.objects.create_user(username='student')
        student_profile, _ = UserProfile.objects.get_or_create(
            user=student
        )
        student_profile.role = 'student'
        student_profile.save()

        mentor = User.objects.create_user(username='mentor')
        mentor_profile, _ = UserProfile.objects.get_or_create(
            user=mentor
        )
        mentor_profile.role = 'mentor'
        mentor_profile.save()

        teacher = User.objects.create_user(username='teacher')
        teacher_profile, _ = UserProfile.objects.get_or_create(
            user=teacher
        )
        teacher_profile.role = 'teacher'
        teacher_profile.save()

        self.client.login(username='admin', password='test-password')

    def test_dashboard_counts_only_students(self):
        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['students_count'], 1)

    def test_ai_statistics_counts_only_students(self):
        response = self.client.get(reverse('ai_statistics'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['students_count'], 1)

    def test_mentor_add_creates_mentor_profile(self):
        response = self.client.post(reverse('mentor_add'), {
            'username': 'new_mentor',
            'first_name': 'Test',
            'last_name': 'Mentor',
            'email': 'mentor@example.com',
            'password': 'strong-password',
        })

        self.assertRedirects(response, reverse('mentors_list'))
        mentor = User.objects.get(username='new_mentor')
        self.assertEqual(mentor.userprofile.role, 'mentor')

    def test_mentor_add_rejects_duplicate_username(self):
        User.objects.create_user(username='new_mentor', password='password')

        response = self.client.post(reverse('mentor_add'), {
            'username': 'new_mentor',
            'password': 'strong-password',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Bu username allaqachon band.')

    @patch('main.views.admin_views.send_telegram_message_to_user')
    def test_course_request_approval_sends_telegram_message(self, send_message):
        student = User.objects.get(username='student')
        student_profile = UserProfile.objects.get(user=student)
        student_profile.telegram_chat_id = '12345'
        student_profile.save()
        course = Course.objects.create(
            title='Python',
            description='Python kursi',
        )
        enrollment = CourseEnrollment.objects.create(
            student=student,
            course=course,
        )

        response = self.client.get(
            reverse('admin_enrollment_approve', args=[enrollment.id])
        )

        self.assertRedirects(response, reverse('admin_course_requests'))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, 'approved')
        send_message.assert_called_once()
