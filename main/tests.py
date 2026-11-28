from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from main.models import UserProfile


class AdminStudentCountTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='test-password',
        )
        UserProfile.objects.create(user=self.admin, role='admin')

        student = User.objects.create_user(username='student')
        UserProfile.objects.create(user=student, role='student')

        mentor = User.objects.create_user(username='mentor')
        UserProfile.objects.create(user=mentor, role='mentor')

        teacher = User.objects.create_user(username='teacher')
        UserProfile.objects.create(user=teacher, role='teacher')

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
