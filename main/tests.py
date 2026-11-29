from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import Mock, patch
import json

from main.models import Course, CourseEnrollment, Lesson, UserProfile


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

        self.student = User.objects.create_user(username='student')
        student_profile, _ = UserProfile.objects.get_or_create(
            user=self.student
        )
        student_profile.role = 'student'
        student_profile.save()

        self.mentor = User.objects.create_user(username='mentor')
        mentor_profile, _ = UserProfile.objects.get_or_create(
            user=self.mentor
        )
        mentor_profile.role = 'mentor'
        mentor_profile.save()

        self.teacher = User.objects.create_user(username='teacher')
        teacher_profile, _ = UserProfile.objects.get_or_create(
            user=self.teacher
        )
        teacher_profile.role = 'teacher'
        teacher_profile.save()

        self.client.login(username='admin', password='test-password')

    def test_dashboard_counts_only_students(self):
        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['students_count'], 1)

    def test_profile_shows_role_panel_and_profile_photo_action(self):
        users_and_dashboards = (
            (self.admin, 'admin_dashboard'),
            (self.teacher, 'teacher_dashboard'),
            (self.mentor, 'mentor_dashboard'),
            (self.student, 'student_dashboard'),
        )

        for user, dashboard_name in users_and_dashboards:
            with self.subTest(role=user.userprofile.role):
                self.client.force_login(user)
                response = self.client.get(reverse('profile'))

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response,
                    f'href="{reverse(dashboard_name)}"',
                )
                self.assertContains(
                    response,
                    f'href="{reverse("user_profile_edit")}"',
                )
                self.assertContains(
                    response,
                    f'href="{reverse("dashboard")}"',
                )

    def test_profile_edit_exposes_image_upload_for_each_role(self):
        for user in (self.admin, self.teacher, self.mentor, self.student):
            with self.subTest(role=user.userprofile.role):
                self.client.force_login(user)
                response = self.client.get(reverse('user_profile_edit'))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'name="profile_image"')
                self.assertContains(response, 'accept="image/*"')

    def test_student_panel_has_link_back_to_general_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('student_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'href="{reverse("dashboard")}"',
        )
        self.assertContains(response, 'Boshqaruv paneliga qaytish')

    def test_dashboard_shows_uploaded_profile_image_as_avatar(self):
        profile = self.student.userprofile
        profile.profile_image.name = 'profiles/avatar.jpg'
        profile.save(update_fields=['profile_image'])

        self.client.force_login(self.student)
        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'src="{profile.profile_image.url}"',
        )
        self.assertContains(response, 'alt="Profil rasmi"')

    def test_admin_users_list_shows_profile_images(self):
        profile = self.student.userprofile
        profile.profile_image.name = 'profiles/student-avatar.jpg'
        profile.save(update_fields=['profile_image'])

        self.client.force_login(self.admin)
        response = self.client.get(reverse('users_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'src="{profile.profile_image.url}"')

    def test_online_compiler_pages_use_local_editors(self):
        for language in ('cpp', 'java'):
            with self.subTest(language=language):
                response = self.client.get(
                    reverse('online_compiler', args=[language])
                )

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response,
                    'id="editor"',
                )
                self.assertContains(
                    response,
                    'Kod paste qilish bloklangan',
                )
                self.assertNotContains(response, 'onecompiler.com')

    @override_settings(
        JUDGE0_API_URL='https://judge0.example',
        JUDGE0_API_KEY='test-key',
    )
    @patch('main.views.lesson_views.requests.post')
    def test_cpp_compiler_run_uses_judge0_api(self, post):
        response_data = {
            'stdout': 'Hello',
            'stderr': None,
            'compile_output': None,
            'status': {'description': 'Accepted'},
            'time': '0.01',
            'memory': 1024,
        }
        api_response = Mock()
        api_response.json.return_value = response_data
        post.return_value = api_response

        response = self.client.post(
            reverse('online_compiler_run', args=['cpp']),
            data=json.dumps({
                'source_code': 'int main() { return 0; }',
                'stdin': '',
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['stdout'], 'Hello')
        self.assertEqual(
            post.call_args.kwargs['json']['language_id'],
            54,
        )
        self.assertEqual(
            post.call_args.kwargs['headers']['X-RapidAPI-Key'],
            'test-key',
        )

    @override_settings(JUDGE0_API_URL='')
    def test_compiler_run_reports_missing_backend_configuration(self):
        response = self.client.post(
            reverse('online_compiler_run', args=['java']),
            data=json.dumps({
                'source_code': 'class Main {}',
                'stdin': '',
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn('JUDGE0_API_URL', response.json()['error'])

    def test_course_edit_saves_cpp_and_java_compiler_options(self):
        course = Course.objects.create(
            title='Dasturlash',
            description='C++ va Java',
            image='courses/programming.jpg',
            teacher=self.teacher,
        )

        response = self.client.post(
            reverse('course_edit', args=[course.id]),
            {
                'title': course.title,
                'description': course.description,
                'teacher': str(self.teacher.id),
                'show_cpp_compiler': 'on',
                'show_java_compiler': 'on',
            },
        )

        self.assertRedirects(response, reverse('courses_list'))
        course.refresh_from_db()
        self.assertTrue(course.show_cpp_compiler)
        self.assertTrue(course.show_java_compiler)

    def test_youtube_lesson_embed_disables_seeking_controls(self):
        course = Course.objects.create(
            title='Video course',
            description='',
            image='courses/video-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Video lesson',
            video_url='https://youtu.be/dQw4w9WgXcQ',
            content='',
        )

        response = self.client.get(
            reverse('lesson_detail', args=[lesson.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_youtube_video'])
        self.assertContains(response, 'controls=0')
        self.assertContains(response, 'disablekb=1')
        self.assertContains(response, 'enablejsapi=1')
        self.assertContains(response, 'js/lesson_video.js')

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
