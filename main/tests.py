from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.files.storage import default_storage
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from unittest.mock import Mock, patch
import ast
import io
import json
import os
import re
import tempfile
import zipfile
from datetime import date, time, timedelta
from pathlib import Path

from PIL import Image
import requests

from main.models import (
    Assignment,
    AssignmentSubmission,
    AcademicDisciplinePenalty,
    AssignmentDeadlinePenalty,
    Course,
    CourseEnrollment,
    Lesson,
    LessonMaterial,
    LessonMaterialProgress,
    LessonProgress,
    MentorStudent,
    Result,
    UserProfile,
    RankingRewardCampaign,
    TeacherRecognitionReward,
    TeacherManualPenalty,
    Certificate,
    EBook,
    ClassSchedule,
    CourseExam,
    CourseExamAttempt,
    CourseExamClassPermission,
    CourseProject,
    CourseProjectClassPermission,
    CourseProjectSubmission,
)
from main.middleware import CanonicalDomainMiddleware
from main.services.ai_provider import get_ai_provider_config
from main.services.assignment_editor import (
    AssignmentEditorError,
    sanitize_assignment_html,
    split_assignment_editor_content,
)
from main.services.statistics_service import (
    average_assignment_percentage,
    normalize_assignment_score,
)
from main.services.certificate_service import get_course_certificate_status
from main.services.discipline_service import (
    get_lesson_discipline_status,
    recompute_lesson_discipline_penalty,
)
from main.services.deadline_service import (
    recompute_assignment_deadline_penalty,
)
from main.services.ranking_reward_service import (
    calculate_course_ranking,
    process_ranking_reward_campaign,
)
from main.services.schedule_service import generate_schedule_assignments
from main.services.python_course_import import _guide_blocks, _guide_pdf, import_python_course_group
from main.services.lesson_guide import has_completed_lesson_guides, record_guide_page_progress
from main.views.exam_views import _assignment_pool, _question_pool
from quiz.models import AnswerOption, Question as QuizQuestion
from quiz.models import Quiz, QuizAttempt
from quiz.models import Quiz, QuizAttempt
from main.forms import EBookForm, TeacherLessonForm


class RoleSidebarTests(TestCase):
    @override_settings(BOT_TOKEN='123456:test-token', BOT_USERNAME='example_bot')
    def test_shared_pages_keep_the_correct_role_sidebar(self):
        roles = (
            ('student', 'O‘quvchi menyusi', 'student_dashboard'),
            ('teacher', 'O‘qituvchi menyusi', 'teacher_dashboard'),
            ('mentor', 'Mentor menyusi', 'mentor_dashboard'),
            ('admin', 'Administrator menyusi', 'admin_dashboard'),
        )
        for role, label, dashboard in roles:
            with self.subTest(role=role):
                user = User.objects.create_user(
                    username=f'sidebar-{role}',
                    is_staff=(role == 'admin'),
                    is_superuser=(role == 'admin'),
                )
                profile = user.userprofile
                profile.role = role
                profile.save(update_fields=['role'])
                self.client.force_login(user)

                sidebar = None
                for page in (dashboard, 'profile', 'generate_telegram_token'):
                    with self.subTest(page=page):
                        response = self.client.get(reverse(page))
                        self.assertContains(response, f'aria-label="{label}"')
                        self.assertContains(response, f'href="{reverse(dashboard)}"')
                        self.assertContains(response, 'data-sidebar-toggle')
                        content = response.content.decode()
                        current_sidebar = content.split('<nav class="sidebar"', 1)[1].split('</nav>', 1)[0]
                        if sidebar is None:
                            sidebar = current_sidebar
                        else:
                            self.assertEqual(current_sidebar, sidebar)


class CppCourseGuideTests(SimpleTestCase):
    def test_guides_render_cpp_code_and_examples_separately(self):
        from reportlab.platypus import Paragraph
        directory = Path(__file__).parent / 'data'
        first = json.loads((directory / 'cpp_course_guides_01_04.json').read_text(encoding='utf-8'))
        second = json.loads((directory / 'cpp_course_guides_05_08.json').read_text(encoding='utf-8'))
        third = json.loads((directory / 'cpp_course_guides_09_12.json').read_text(encoding='utf-8'))
        fourth = json.loads((directory / 'cpp_course_guides_13_16.json').read_text(encoding='utf-8'))
        fifth = json.loads((directory / 'cpp_course_guides_17_20.json').read_text(encoding='utf-8'))
        sixth = json.loads((directory / 'cpp_course_guides_21_24.json').read_text(encoding='utf-8'))
        lessons = (first + second['lessons'] + third['lessons'] + fourth['lessons']
                   + fifth['lessons'] + sixth['lessons'])
        self.assertEqual([lesson['order'] for lesson in lessons], list(range(1, 25)))
        for lesson in lessons:
            with self.subTest(lesson=lesson['order']):
                guide = '\n\n'.join(lesson['guide'])
                blocks = list(_guide_blocks(guide))
                self.assertTrue(any(kind == 'cpp' for kind, _ in blocks))
                self.assertTrue(any(kind == 'note' for kind, _ in blocks))
                with patch('main.services.python_course_import.Paragraph', wraps=Paragraph) as paragraph:
                    pdf = _guide_pdf({'title': lesson['title'], 'guide': guide}, language='cpp')
                self.assertTrue(pdf.startswith(b'%PDF-'))
                self.assertGreaterEqual(len(re.findall(rb'/Type\s*/Page\b', pdf)), 2)
                self.assertTrue(any(call.args[0] == 'C++ KODI' for call in paragraph.call_args_list))
                self.assertTrue(any(
                    call.args[1].name == 'PythonCourseCode'
                    and '#include&nbsp;&lt;iostream&gt;' in call.args[0]
                    and '&nbsp;&nbsp;&nbsp;&nbsp;cout' in call.args[0]
                    for call in paragraph.call_args_list
                ))


class PythonCourseFirstGroupTests(SimpleTestCase):
    def test_examples_keep_actual_input_and_output_lines(self):
        examples = (
            (1, 4, "Ikki son yig'indisi", "\n\nKirish:\n4\n3\n\nChiqish:\n7"),
            (2, 6, "Soat va daqiqa", "\n\nKirish:\n130\n\nChiqish:\n2\n10"),
            (5, 18, "Ikki ism", "\n\nKirish:\nAli\nVali\n\nChiqish:\nAli Vali"),
            (6, 21, "Elementni almashtirish", "\n\nKirish:\n4\n7\n9\n\nChiqish:\n4\n9"),
        )
        for number, order, title, expected in examples:
            with self.subTest(order=order, title=title):
                path = Path(__file__).parent / 'data' / f'python_course_group_{number:02d}.json'
                group = json.loads(path.read_text(encoding='utf-8'))
                lesson = next(item for item in group['lessons'] if item['order'] == order)
                description = dict(lesson['assignments'])[title]
                self.assertIn(expected, description)

    def test_expanded_guides_render_at_least_two_pages(self):
        directory = Path(__file__).parent / 'data'
        for number in range(1, 8):
            group = json.loads(
                (directory / f'python_course_group_{number:02d}.json')
                .read_text(encoding='utf-8')
            )
            for lesson in group['lessons']:
                with self.subTest(lesson=lesson['order']):
                    pdf = _guide_pdf(lesson)
                    self.assertGreaterEqual(len(re.findall(rb'/Type\s*/Page\b', pdf)), 2)

    def test_guides_have_valid_distinct_code_blocks_and_notes(self):
        directory = Path(__file__).parent / 'data'
        for number in range(1, 8):
            group = json.loads(
                (directory / f'python_course_group_{number:02d}.json')
                .read_text(encoding='utf-8')
            )
            for lesson in group['lessons']:
                with self.subTest(lesson=lesson['order']):
                    blocks = list(_guide_blocks(lesson['guide']))
                    self.assertTrue(any(kind == 'heading' for kind, _ in blocks))
                    self.assertTrue(any(kind == 'note' for kind, _ in blocks))
                    code_blocks = [text for kind, text in blocks if kind == 'python']
                    self.assertTrue(code_blocks)
                    for code in code_blocks:
                        ast.parse(code)

    def test_pdf_styles_code_notes_and_examples_without_losing_indentation(self):
        from reportlab.platypus import Paragraph
        lesson = {
            'title': 'Sinov',
            'guide': (
                '## Tushuncha\n\nIzoh matni.\n\n'
                '```python\nif x < 3:\n    print("A  B")\n# izoh\n```\n\n'
                '```input\n3\n```\n\n```output\nA  B\n```\n\n'
                '> `x < 3` shartini tekshiring.'
            ),
        }
        with patch('main.services.python_course_import.Paragraph', wraps=Paragraph) as paragraph:
            pdf = _guide_pdf(lesson)
        self.assertTrue(pdf.startswith(b'%PDF-'))
        calls = paragraph.call_args_list
        code = next(call for call in calls if call.args[1].name == 'PythonCourseCode')
        self.assertIn('if&nbsp;x&nbsp;&lt;&nbsp;3:', code.args[0])
        self.assertIn('&nbsp;&nbsp;&nbsp;&nbsp;print("A&nbsp;&nbsp;B")', code.args[0])
        self.assertIn('<font color="#557965">#&nbsp;izoh</font>', code.args[0])
        self.assertTrue(any(call.args[1].name == 'PythonCourseNote' for call in calls))
        self.assertEqual(
            sum(call.args[1].name == 'PythonCourseExample' for call in calls), 2,
        )
        self.assertTrue(any(
            call.args[1].name == 'PythonCourseExample' and call.args[0] == 'A&nbsp;&nbsp;B'
            for call in calls
        ))

    def test_unclosed_or_unknown_guide_blocks_are_rejected(self):
        for guide in ('```python\nprint(1)', '```unknown\ntext\n```', '```python\n```'):
            with self.subTest(guide=guide), self.assertRaises(ValueError):
                list(_guide_blocks(guide))

    def test_pdf_preserves_unicode_in_code_blocks(self):
        from reportlab.platypus import Paragraph
        lesson = {'title': 'Sinov', 'guide': '```python\nprint("o‘quvchi")\n```'}
        with patch('main.services.python_course_import.Paragraph', wraps=Paragraph) as paragraph:
            _guide_pdf(lesson)
        code = next(
            call for call in paragraph.call_args_list
            if call.args[1].name == 'PythonCourseUnicodeCode'
        )
        self.assertIn('o‘quvchi', code.args[0])

    def test_updated_code_questions_match_their_correct_options(self):
        cases = {
            2: [], 4: ['4'], 5: [], 9: [], 16: [], 18: [],
            19: [], 20: [], 22: ['3', '5', '5', '8'], 23: [],
        }
        directory = Path(__file__).parent / 'data'
        for order, values in cases.items():
            with self.subTest(lesson=order):
                group = json.loads(
                    (directory / f'python_course_group_{(order - 1) // 4 + 1:02d}.json')
                    .read_text(encoding='utf-8')
                )
                lesson = next(item for item in group['lessons'] if item['order'] == order)
                question, options = lesson['questions'][0]
                code = question.split('\n\n', 1)[1]
                output = io.StringIO()
                with patch('builtins.input', side_effect=values), patch('sys.stdout', output):
                    exec(code, {})
                self.assertEqual(output.getvalue().strip(), options[0])

    def test_updated_list_questions_match_python_results(self):
        directory = Path(__file__).parent / 'data'
        for order in (25, 26, 27, 28):
            with self.subTest(lesson=order):
                group = json.loads(
                    (directory / f'python_course_group_{(order - 1) // 4 + 1:02d}.json')
                    .read_text(encoding='utf-8')
                )
                lesson = next(item for item in group['lessons'] if item['order'] == order)
                question, options = lesson['questions'][0]
                code = question.split('\n\n', 1)[1]
                namespace = {}
                if order in (25, 26):
                    exec(code, namespace)
                    result = namespace['a']
                else:
                    lines = code.splitlines()
                    exec('\n'.join(lines[:-1]), namespace)
                    result = eval(lines[-1], namespace)
                self.assertEqual(str(result), options[0])

    def test_first_group_has_usable_lesson_and_exam_material(self):
        path = Path(__file__).parent / 'data' / 'python_course_group_01.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(group['group_number'], 1)
        self.assertEqual([lesson['order'] for lesson in group['lessons']], [1, 2, 3, 4])
        for lesson in group['lessons']:
            with self.subTest(lesson=lesson['order']):
                self.assertTrue(lesson['guide'].strip())
                self.assertEqual(len(lesson['assignments']), 5)
                self.assertTrue(all(title.strip() and description.strip()
                                    for title, description in lesson['assignments']))
                self.assertEqual(len(lesson['questions']), 10)
                for question, options in lesson['questions']:
                    self.assertTrue(question.strip())
                    self.assertEqual(len(options), 4)
                    self.assertEqual(len(set(options)), 4)
                    self.assertTrue(all(option.strip() for option in options))

    def test_project_solution_matches_published_example(self):
        path = Path(__file__).parent / 'data' / 'python_course_group_01.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        output = io.StringIO()
        with patch('builtins.input', side_effect=['Ali', '7-B', '14']):
            with patch('sys.stdout', output):
                exec(group['project']['solution'], {})
        self.assertEqual(output.getvalue(), 'Ism: Ali\nSinf: 7-B\nKeyingi yosh: 15\n')

    def test_second_group_project_solution_matches_example(self):
        path = Path(__file__).parent / 'data' / 'python_course_group_02.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        output = io.StringIO()
        with patch('builtins.input', side_effect=['12.5', '4', '10', '3']):
            with patch('sys.stdout', output):
                exec(group['project']['solution'], {})
        self.assertEqual(output.getvalue(), '50.00\n5.00\n48.00\n')

    def test_third_group_project_solution_and_guide_indentation(self):
        path = Path(__file__).parent / 'data' / 'python_course_group_03.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        output = io.StringIO()
        with patch('builtins.input', side_effect=['12', '70']):
            with patch('sys.stdout', output):
                exec(group['project']['solution'], {})
        self.assertEqual(output.getvalue(), 'Qabul qilindi\n')
        from reportlab.platypus import Paragraph
        with patch('main.services.python_course_import.Paragraph', wraps=Paragraph) as paragraph:
            _guide_pdf(group['lessons'][0])
        self.assertTrue(any(
            '&nbsp;&nbsp;&nbsp;&nbsp;print(' in call.args[0]
            for call in paragraph.call_args_list
        ))

    def test_fourth_group_project_example_and_empty_input(self):
        path = Path(__file__).parent / 'data' / 'python_course_group_04.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        for values, expected in (
            (['3', '50000', '100000', '125000'], '275000\n2\n'),
            (['0'], '0\n0\n'),
        ):
            with self.subTest(values=values):
                output = io.StringIO()
                with patch('builtins.input', side_effect=values), patch('sys.stdout', output):
                    exec(group['project']['solution'], {})
                self.assertEqual(output.getvalue(), expected)

    def test_fifth_group_project_example_and_case_handling(self):
        path = Path(__file__).parent / 'data' / 'python_course_group_05.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        for values, expected in (
            (['Ali', 'Salom Ali'], 'ALI\n9\n2\n'),
            (['  Nodir  ', 'A a'], 'NODIR\n3\n2\n'),
        ):
            with self.subTest(values=values):
                output = io.StringIO()
                with patch('builtins.input', side_effect=values), patch('sys.stdout', output):
                    exec(group['project']['solution'], {})
                self.assertEqual(output.getvalue(), expected)

    def test_list_group_project_examples_and_boundaries(self):
        cases = (
            (6, ['4', '70', '59', '60', '100'], '289\n3\n'),
            (6, ['0'], '0\n0\n'),
            (6, ['2', '0', '59'], '59\n0\n'),
            (7, ['4', '50', '70', '20', '50', '20'], '3\n20\n20\n50\n'),
            (7, ['0', '50'], '0\n'),
            (7, ['2', '0', '1', '2'], '0\n'),
        )
        for number, values, expected in cases:
            with self.subTest(group=number, values=values):
                path = Path(__file__).parent / 'data' / f'python_course_group_{number:02d}.json'
                group = json.loads(path.read_text(encoding='utf-8'))
                output = io.StringIO()
                with patch('builtins.input', side_effect=values), patch('sys.stdout', output):
                    exec(group['project']['solution'], {})
                self.assertEqual(output.getvalue(), expected)


class PythonCourseImportTests(TestCase):
    def test_replaced_guide_requires_reading_again_without_deleting_progress(self):
        teacher = User.objects.create_user(username='python_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        student = User.objects.create_user(username='python_student')
        path = Path(__file__).parent / 'data' / 'python_course_group_01.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                course, _ = import_python_course_group(group, teacher.username)
                lesson = Lesson.objects.get(course=course, order=1)
                material = LessonMaterial.objects.get(lesson=lesson)
                progress = record_guide_page_progress(student, material, 1, 1)
                self.assertTrue(has_completed_lesson_guides(student, lesson))
                original_name = material.file.name
                material.file = default_storage.save(
                    'materials/revised.pdf', ContentFile(_guide_pdf(group['lessons'][0])),
                )
                material.save(update_fields=['file'])
                self.assertTrue(default_storage.exists(original_name))
                self.assertFalse(has_completed_lesson_guides(student, lesson))
                progress.refresh_from_db()
                self.assertIsNotNone(progress.completed_at)
                record_guide_page_progress(student, material, 1, 2)
                self.assertFalse(has_completed_lesson_guides(student, lesson))
                record_guide_page_progress(student, material, 2, 2)
                self.assertTrue(has_completed_lesson_guides(student, lesson))

    def test_import_creates_usable_exam_and_refuses_duplicate(self):
        teacher = User.objects.create_user(username='python_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        student = User.objects.create_user(username='python_student')
        student.userprofile.role = 'student'
        student.userprofile.class_name = '7-B'
        student.userprofile.save()
        path = Path(__file__).parent / 'data' / 'python_course_group_01.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                course, exam = import_python_course_group(group, teacher.username)
                lessons = list(Lesson.objects.filter(course=course).order_by('order'))
                self.assertEqual(course.teacher, teacher)
                self.assertTrue(course.show_compiler)
                self.assertFalse(course.show_cpp_compiler)
                self.assertTrue(course.image.storage.exists(course.image.name))
                self.assertEqual(len(lessons), 4)
                self.assertEqual(len(_question_pool(lessons)), 40)
                self.assertEqual(len(_assignment_pool(lessons, student)), 20)
                self.assertEqual(exam.group_number, 1)
                self.assertEqual(course.projects.count(), 1)
                self.assertEqual(LessonMaterial.objects.filter(lesson__in=lessons).count(), 4)
                CourseEnrollment.objects.create(
                    student=student, course=course, status='approved',
                )
                CourseExamClassPermission.objects.create(
                    exam=exam, class_name='7-B', granted_by=teacher,
                )
                self.client.force_login(student)
                response = self.client.post(reverse('course_exam_start', args=[exam.id]))
                attempt = CourseExamAttempt.objects.get(exam=exam, student=student)
                self.assertRedirects(response, reverse('course_exam_attempt', args=[attempt.id]))
                self.assertEqual(len(attempt.question_ids), 10)
                self.assertEqual(len(attempt.assignment_ids), 5)
                for material in LessonMaterial.objects.filter(lesson__in=lessons):
                    with material.file.open('rb') as pdf:
                        self.assertEqual(pdf.read(5), b'%PDF-')
                with self.assertRaisesMessage(ValueError, 'allaqachon mavjud'):
                    import_python_course_group(group, teacher.username)
                self.assertEqual(Course.objects.filter(title='Python darsi').count(), 1)

    def test_import_failure_removes_new_files_and_rolls_back(self):
        teacher = User.objects.create_user(username='python_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        path = Path(__file__).parent / 'data' / 'python_course_group_01.json'
        group = json.loads(path.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                with patch('main.services.python_course_import.Quiz.objects.create',
                           side_effect=RuntimeError('test failure')):
                    with self.assertRaisesMessage(RuntimeError, 'test failure'):
                        import_python_course_group(group, teacher.username)
                self.assertFalse(Course.objects.filter(title='Python darsi').exists())
                self.assertFalse(any(path.is_file() for path in Path(media_root).rglob('*')))

    def test_second_group_appends_without_replacing_existing_content(self):
        teacher = User.objects.create_user(username='python_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        directory = Path(__file__).parent / 'data'
        first = json.loads((directory / 'python_course_group_01.json').read_text(encoding='utf-8'))
        second = json.loads((directory / 'python_course_group_02.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                with self.assertRaisesMessage(ValueError, 'mavjud Python darsi'):
                    import_python_course_group(second, teacher.username)
                course, first_exam = import_python_course_group(first, teacher.username)
                first_lesson = Lesson.objects.get(course=course, order=1)
                updated_course, second_exam = import_python_course_group(second, teacher.username)
                self.assertEqual(updated_course.pk, course.pk)
                self.assertTrue(Lesson.objects.filter(pk=first_lesson.pk).exists())
                self.assertTrue(CourseExam.objects.filter(pk=first_exam.pk).exists())
                self.assertEqual(second_exam.group_number, 2)
                self.assertEqual(Lesson.objects.filter(course=course).count(), 8)
                self.assertEqual(Assignment.objects.filter(lesson__course=course).count(), 40)
                self.assertEqual(QuizQuestion.objects.filter(quiz__lesson__course=course).count(), 80)
                self.assertEqual(CourseProject.objects.filter(course=course).count(), 2)
                with self.assertRaisesMessage(ValueError, 'allaqachon mavjud'):
                    import_python_course_group(second, teacher.username)
                self.assertEqual(Lesson.objects.filter(course=course).count(), 8)
                third = json.loads((directory / 'python_course_group_03.json').read_text(encoding='utf-8'))
                _, third_exam = import_python_course_group(third, teacher.username)
                self.assertEqual(third_exam.group_number, 3)
                self.assertEqual(Lesson.objects.filter(course=course).count(), 12)
                fourth = json.loads((directory / 'python_course_group_04.json').read_text(encoding='utf-8'))
                _, fourth_exam = import_python_course_group(fourth, teacher.username)
                self.assertEqual(fourth_exam.group_number, 4)
                lessons = list(Lesson.objects.filter(course=course, order__gte=13).order_by('order'))
                self.assertEqual(len(lessons), 4)
                self.assertEqual(len(_question_pool(lessons)), 40)
                self.assertEqual(Assignment.objects.filter(lesson__in=lessons).count(), 20)
                with self.assertRaisesMessage(ValueError, 'allaqachon mavjud'):
                    import_python_course_group(fourth, teacher.username)
                fifth = json.loads((directory / 'python_course_group_05.json').read_text(encoding='utf-8'))
                _, fifth_exam = import_python_course_group(fifth, teacher.username)
                self.assertEqual(fifth_exam.group_number, 5)
                lessons = list(Lesson.objects.filter(course=course, order__gte=17).order_by('order'))
                self.assertEqual(len(lessons), 4)
                self.assertEqual(len(_question_pool(lessons)), 40)
                self.assertEqual(Assignment.objects.filter(lesson__in=lessons).count(), 20)
                with self.assertRaisesMessage(ValueError, 'allaqachon mavjud'):
                    import_python_course_group(fifth, teacher.username)
                for number in (6, 7):
                    with self.subTest(group=number):
                        group = json.loads(
                            (directory / f'python_course_group_{number:02d}.json')
                            .read_text(encoding='utf-8')
                        )
                        _, exam = import_python_course_group(group, teacher.username)
                        self.assertEqual(exam.group_number, number)
                        lessons = list(Lesson.objects.filter(
                            course=course, order__gte=(number - 1) * 4 + 1,
                            order__lte=number * 4,
                        ).order_by('order'))
                        self.assertEqual(len(lessons), 4)
                        self.assertEqual(len(_question_pool(lessons)), 40)
                        self.assertEqual(Assignment.objects.filter(lesson__in=lessons).count(), 20)
                        self.assertTrue(CourseProject.objects.filter(
                            course=course, group_number=number,
                        ).exists())
                        self.assertEqual(LessonMaterial.objects.filter(lesson__in=lessons).count(), 4)
                        with self.assertRaisesMessage(ValueError, 'allaqachon mavjud'):
                            import_python_course_group(group, teacher.username)


class CourseExamTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='exam_teacher',
            password='password',
        )
        teacher_profile, _ = UserProfile.objects.get_or_create(user=self.teacher)
        teacher_profile.role = 'teacher'
        teacher_profile.save()
        self.teacher.userprofile.role = 'teacher'
        self.teacher.userprofile.save()

        self.student = User.objects.create_user(
            username='exam_student',
            password='password',
        )
        student_profile, _ = UserProfile.objects.get_or_create(user=self.student)
        student_profile.role = 'student'
        student_profile.class_name = 'C++ 1'
        student_profile.save()
        self.student.userprofile.class_name = 'C++ 1'
        self.student.userprofile.save()

        self.course = Course.objects.create(
            teacher=self.teacher,
            title='C++ dars',
            description='Kurs',
            image='courses/exam-course.jpg',
        )
        self.lessons = [
            Lesson.objects.create(
                course=self.course,
                title=f'Dars {number}',
                content='Dars mazmuni',
                order=number,
            )
            for number in range(1, 5)
        ]
        for lesson in self.lessons:
            quiz = Quiz.objects.create(
                lesson=lesson,
                title=f'{lesson.title} testi',
                is_active=True,
            )
            for question_number in range(3):
                question = QuizQuestion.objects.create(
                    quiz=quiz,
                    title=f'{lesson.title} savoli {question_number}',
                    question_type='single',
                    is_active=True,
                )
                for option_number in range(4):
                    AnswerOption.objects.create(
                        question=question,
                        text=f'Javob {option_number}',
                        is_correct=(option_number == 0),
                    )
            for assignment_number in range(2):
                Assignment.objects.create(
                    lesson=lesson,
                    title=f'{lesson.title} masalasi {assignment_number}',
                    description='Masala sharti',
                    assignment_type='code',
                )

        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        self.exam = CourseExam.objects.create(
            course=self.course,
            group_number=1,
            title='Birinchi imtihon',
        )

    def test_students_see_only_five_assignments_per_lesson(self):
        lesson = self.lessons[0]
        for assignment_number in range(8):
            Assignment.objects.create(
                lesson=lesson,
                title=f'{lesson.title} qo‘shimcha masalasi {assignment_number}',
                description='Masala sharti',
                assignment_type='code',
            )

        self.client.force_login(self.student)
        student_response = self.client.get(
            reverse('lesson_detail', args=[lesson.id]),
        )
        self.assertEqual(student_response.status_code, 200)
        self.assertEqual(len(student_response.context['assignments']), 5)

        self.client.force_login(self.teacher)
        teacher_response = self.client.get(
            reverse('lesson_detail', args=[lesson.id]),
        )
        self.assertEqual(teacher_response.status_code, 200)
        self.assertEqual(len(teacher_response.context['assignments']), 10)

    def test_student_cannot_start_without_teacher_class_permission(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse('course_exam_start', args=[self.exam.id]),
        )

        self.assertRedirects(
            response,
            reverse('course_detail', args=[self.course.id]),
        )
        self.assertFalse(CourseExamAttempt.objects.exists())

    def test_teacher_grants_class_and_student_submits_random_exam(self):
        self.client.force_login(self.teacher)
        manager_response = self.client.get(
            reverse('teacher_course_exams', args=[self.course.id]),
        )
        self.assertEqual(manager_response.status_code, 200)
        self.assertContains(manager_response, 'C++ 1')

        self.client.post(
            reverse('teacher_exam_grant_class', args=[self.exam.id]),
            {'class_name': 'C++ 1'},
        )
        self.assertTrue(
            CourseExamClassPermission.objects.filter(
                exam=self.exam,
                class_name='C++ 1',
            ).exists()
        )

        self.client.force_login(self.student)
        start_response = self.client.post(
            reverse('course_exam_start', args=[self.exam.id]),
        )
        attempt = CourseExamAttempt.objects.get(exam=self.exam, student=self.student)
        self.assertRedirects(
            start_response,
            reverse('course_exam_attempt', args=[attempt.id]),
        )
        self.assertEqual(len(attempt.question_ids), 10)
        self.assertEqual(len(attempt.assignment_ids), 5)

        question = QuizQuestion.objects.get(pk=attempt.question_ids[0])
        question.title = 'Natija?\nif x < 3:\n    print(x)'
        question.save(update_fields=['title'])
        option = question.options.first()
        option.text = '  bir\n    ikki  '
        option.save(update_fields=['text'])
        assignment = Assignment.objects.get(pk=attempt.assignment_ids[0])
        assignment.description = 'Kod:\nfor i in range(2):\n    print(i)'
        assignment.save(update_fields=['description'])
        response = self.client.get(reverse('course_exam_attempt', args=[attempt.id]))
        self.assertContains(
            response,
            '<span class="question-content">Natija?\nif x &lt; 3:\n    print(x)</span>',
        )
        self.assertContains(response, '<span class="question-content">  bir\n    ikki  </span>')
        self.assertContains(response, 'Kod:\nfor i in range(2):\n    print(i)')
        self.assertContains(response, 'css/question_content.css')

        submitted_answers = {}
        for question in QuizQuestion.objects.filter(id__in=attempt.question_ids):
            correct_option = question.options.get(is_correct=True)
            submitted_answers[f'question_{question.id}'] = str(correct_option.id)
        for assignment_id in attempt.assignment_ids:
            submitted_answers[f'assignment_{assignment_id}'] = 'Yechim'

        submit_response = self.client.post(
            reverse('course_exam_attempt', args=[attempt.id]),
            submitted_answers,
        )

        attempt.refresh_from_db()
        self.assertRedirects(
            submit_response,
            reverse('course_exam_attempt', args=[attempt.id]),
        )
        self.assertEqual(attempt.status, 'submitted')
        self.assertEqual(attempt.correct_answers, 10)
        self.assertEqual(attempt.percentage, 100)

    def test_teacher_can_create_update_and_delete_exam(self):
        self.client.force_login(self.teacher)
        self.exam.delete()

        add_response = self.client.post(
            reverse('teacher_exam_add', args=[self.course.id]),
            {'group_number': '1', 'title': 'Yangi imtihon'},
        )
        exam = CourseExam.objects.get(course=self.course, group_number=1)
        self.assertRedirects(
            add_response,
            reverse('teacher_course_exams', args=[self.course.id]),
        )

        edit_response = self.client.post(
            reverse('teacher_exam_edit', args=[exam.id]),
            {'title': 'Yangilangan imtihon', 'is_active': 'on'},
        )
        exam.refresh_from_db()
        self.assertEqual(exam.title, 'Yangilangan imtihon')
        self.assertTrue(exam.is_active)

        delete_response = self.client.post(
            reverse('teacher_exam_delete', args=[exam.id]),
        )
        self.assertFalse(CourseExam.objects.filter(id=exam.id).exists())
        self.assertRedirects(
            delete_response,
            reverse('teacher_course_exams', args=[self.course.id]),
        )


class CourseProjectTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='project_teacher',
            password='password',
        )
        teacher_profile, _ = UserProfile.objects.get_or_create(user=self.teacher)
        teacher_profile.role = 'teacher'
        teacher_profile.save()
        self.teacher.userprofile.role = 'teacher'
        self.teacher.userprofile.save()

        self.student = User.objects.create_user(
            username='project_student',
            password='password',
        )
        student_profile, _ = UserProfile.objects.get_or_create(user=self.student)
        student_profile.role = 'student'
        student_profile.class_name = 'C++ 1'
        student_profile.save()
        self.student.userprofile.role = 'student'
        self.student.userprofile.class_name = 'C++ 1'
        self.student.userprofile.save()

        self.course = Course.objects.create(
            teacher=self.teacher,
            title='C++ dars',
            description='Kurs',
            image='courses/project-course.jpg',
        )
        self.lessons = [
            Lesson.objects.create(
                course=self.course,
                title=f'Dars {number}',
                content='Dars mazmuni',
                order=number,
            )
            for number in range(1, 5)
        ]
        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        self.project = CourseProject.objects.create(
            course=self.course,
            group_number=1,
            title='Mini loyiha: Aqlli kassa cheki',
            theory='O‘zgaruvchilar va cin/cout.',
            description='Mahsulot narxidan chek hisoblang.',
            solution='TEACHER_ONLY_SECRET\n#include <iostream>',
        )

    def test_student_sees_project_instructions_but_not_solution(self):
        self.client.force_login(self.student)

        blocked_response = self.client.get(
            reverse('course_project_detail', args=[self.project.id]),
        )
        self.assertRedirects(
            blocked_response,
            reverse('course_detail', args=[self.course.id]),
        )

        course_response = self.client.get(
            reverse('course_detail', args=[self.course.id]),
        )
        self.assertContains(course_response, self.project.title)
        self.assertContains(
            course_response,
            'O‘qituvchi sinfingizga ruxsat bergach ochiladi',
        )
        self.assertNotContains(
            course_response,
            reverse('course_project_detail', args=[self.project.id]),
        )

        self.client.force_login(self.teacher)
        manager_response = self.client.get(
            reverse('teacher_course_projects', args=[self.course.id]),
        )
        self.assertContains(manager_response, 'C++ 1')
        self.client.post(
            reverse('teacher_project_grant_class', args=[self.project.id]),
            {'class_name': 'C++ 1'},
        )
        permission = CourseProjectClassPermission.objects.get(
            project=self.project,
            class_name='C++ 1',
        )
        self.client.force_login(self.teacher)
        permission_manager_response = self.client.get(
            reverse('teacher_course_projects', args=[self.course.id]),
        )
        self.assertContains(permission_manager_response, 'Yopish')

        other_student = User.objects.create_user(
            username='other_project_student',
            password='password',
        )
        other_profile, _ = UserProfile.objects.get_or_create(
            user=other_student,
        )
        other_profile.role = 'student'
        other_profile.class_name = 'C++ 2'
        other_profile.save()
        other_student.userprofile.role = 'student'
        other_student.userprofile.class_name = 'C++ 2'
        other_student.userprofile.save()
        CourseEnrollment.objects.create(
            student=other_student,
            course=self.course,
            status='approved',
        )
        self.client.force_login(other_student)
        other_class_response = self.client.get(
            reverse('course_project_detail', args=[self.project.id]),
        )
        self.assertRedirects(
            other_class_response,
            reverse('course_detail', args=[self.course.id]),
        )

        self.client.force_login(self.student)
        response = self.client.get(
            reverse('course_project_detail', args=[self.project.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.project.theory)
        self.assertContains(response, self.project.description)
        self.assertNotContains(response, 'TEACHER_ONLY_SECRET')
        self.assertNotContains(response, '#include &lt;iostream&gt;')

        course_response = self.client.get(
            reverse('course_detail', args=[self.course.id]),
        )
        self.assertContains(
            course_response,
            reverse('course_project_detail', args=[self.project.id]),
        )
        self.assertNotContains(course_response, 'TEACHER_ONLY_SECRET')

        self.client.force_login(self.teacher)
        self.client.post(
            reverse(
                'teacher_project_revoke_class',
                args=[self.project.id, permission.id],
            ),
        )
        self.assertFalse(
            CourseProjectClassPermission.objects.filter(
                project=self.project,
                class_name='C++ 1',
            ).exists()
        )
        self.client.force_login(self.student)
        revoked_response = self.client.get(
            reverse('course_project_detail', args=[self.project.id]),
        )
        self.assertRedirects(
            revoked_response,
            reverse('course_detail', args=[self.course.id]),
        )

    def test_teacher_can_read_and_crud_project_solution(self):
        for number in range(5, 9):
            Lesson.objects.create(
                course=self.course,
                title=f'Dars {number}',
                content='Dars mazmuni',
                order=number,
            )
        self.client.force_login(self.teacher)

        manager_response = self.client.get(
            reverse('teacher_course_projects', args=[self.course.id]),
        )
        self.assertEqual(manager_response.status_code, 200)
        self.assertContains(manager_response, 'TEACHER_ONLY_SECRET')
        self.assertEqual(
            manager_response.context['project_templates']['2']['title'],
            'Mini loyiha: Tanlovga qabulni tekshirish',
        )

        add_response = self.client.post(
            reverse('teacher_project_add', args=[self.course.id]),
            {
                'group_number': '2',
                'title': 'Ikkinchi loyiha',
                'theory': 'Ikkinchi nazariya',
                'description': 'Ikkinchi topshiriq',
                'solution': 'Ikkinchi maxfiy yechim',
            },
        )
        self.assertTrue(
            CourseProject.objects.filter(
                course=self.course,
                group_number=2,
                solution='Ikkinchi maxfiy yechim',
            ).exists()
        )
        self.assertRedirects(
            add_response,
            reverse('teacher_course_projects', args=[self.course.id]),
        )

        edit_response = self.client.post(
            reverse('teacher_project_edit', args=[self.project.id]),
            {
                'title': 'Loyiha yangilandi',
                'theory': 'Nazariya yangilandi',
                'description': 'Topshiriq yangilandi',
                'solution': 'Yangi maxfiy yechim',
                'is_active': 'on',
            },
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.solution, 'Yangi maxfiy yechim')
        self.assertTrue(self.project.is_active)
        self.assertRedirects(
            edit_response,
            reverse('teacher_course_projects', args=[self.course.id]),
        )

        delete_response = self.client.post(
            reverse('teacher_project_delete', args=[self.project.id]),
        )
        self.assertFalse(CourseProject.objects.filter(id=self.project.id).exists())
        self.assertRedirects(
            delete_response,
            reverse('teacher_course_projects', args=[self.course.id]),
        )

    def test_other_teacher_cannot_view_project_solution(self):
        other_teacher = User.objects.create_user(
            username='other_project_teacher',
            password='password',
        )
        profile, _ = UserProfile.objects.get_or_create(user=other_teacher)
        profile.role = 'teacher'
        profile.save()
        other_teacher.userprofile.role = 'teacher'
        other_teacher.userprofile.save()
        self.client.force_login(other_teacher)

        response = self.client.get(
            reverse('teacher_course_projects', args=[self.course.id]),
        )

        self.assertRedirects(response, '/')

    def test_python_project_manager_does_not_offer_cpp_templates(self):
        self.course.show_compiler = True
        self.course.save(update_fields=['show_compiler'])
        self.project.delete()
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse('teacher_course_projects', args=[self.course.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['project_templates']['1']['solution'], '')
        self.assertNotContains(response, '#include')

    def test_project_submission_requires_class_permission(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse('course_project_submit', args=[self.project.id]),
            data=json.dumps({
                'source_code': 'int main() { return 0; }',
                'stdin': '',
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(CourseProjectSubmission.objects.exists())

    @override_settings(JUDGE0_API_URL='https://judge0.example')
    @patch('main.views.project_views.run_compiler')
    def test_python_project_uses_python_for_editing_and_submission(self, run_compiler_mock):
        self.course.show_compiler = True
        self.course.save(update_fields=['show_compiler'])
        CourseProjectClassPermission.objects.create(
            project=self.project,
            class_name='C++ 1',
            granted_by=self.teacher,
        )
        run_compiler_mock.return_value = {
            'stdout': 'Salom',
            'stderr': '',
            'compile_output': '',
            'status': 'Accepted',
        }
        self.client.force_login(self.student)

        page = self.client.get(reverse('course_project_detail', args=[self.project.id]))
        self.assertContains(page, 'ace/mode/python')
        self.assertContains(page, reverse('online_compiler_run', args=['python']))
        self.assertContains(page, 'Python yechimingiz')
        self.assertNotContains(page, 'C++17')

        response = self.client.post(
            reverse('course_project_submit', args=[self.project.id]),
            data=json.dumps({'source_code': 'print("Salom")', 'stdin': ''}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        run_compiler_mock.assert_called_once_with('python', 'print("Salom")', '')
        self.assertEqual(CourseProjectSubmission.objects.get().stdout, 'Salom')

    @override_settings(JUDGE0_API_URL='https://judge0.example')
    @patch('main.views.project_views.run_compiler')
    def test_student_submission_is_saved_and_teacher_can_grade_it(
        self,
        run_compiler_mock,
    ):
        CourseProjectClassPermission.objects.create(
            project=self.project,
            class_name='C++ 1',
            granted_by=self.teacher,
        )
        run_compiler_mock.return_value = {
            'stdout': 'To‘lov: 32400.00',
            'stderr': '',
            'compile_output': '',
            'status': 'Accepted',
            'time': '0.01',
            'memory': 1024,
        }

        self.client.force_login(self.student)
        submit_response = self.client.post(
            reverse('course_project_submit', args=[self.project.id]),
            data=json.dumps({
                'source_code': 'int main() { return 0; }',
                'stdin': 'Daftar 12000 3 10',
            }),
            content_type='application/json',
        )

        self.assertEqual(submit_response.status_code, 200)
        submission = CourseProjectSubmission.objects.get()
        self.assertEqual(submission.source_code, 'int main() { return 0; }')
        self.assertEqual(submission.stdin, 'Daftar 12000 3 10')
        self.assertEqual(submission.stdout, 'To‘lov: 32400.00')
        self.assertEqual(submission.compiler_status, 'Accepted')
        run_compiler_mock.assert_called_once_with(
            'cpp',
            'int main() { return 0; }',
            'Daftar 12000 3 10',
        )

        self.client.force_login(self.teacher)
        submissions_response = self.client.get(
            reverse('teacher_project_submissions', args=[self.project.id]),
        )
        self.assertEqual(submissions_response.status_code, 200)
        self.assertContains(submissions_response, 'To‘lov: 32400.00')
        self.assertContains(submissions_response, 'Daftar 12000 3 10')

        grade_response = self.client.post(
            reverse(
                'teacher_grade_project_submission',
                args=[submission.id],
            ),
            {
                'score': '92',
                'teacher_feedback': 'Yaxshi bajarilgan.',
            },
        )
        self.assertRedirects(
            grade_response,
            reverse('teacher_project_submissions', args=[self.project.id]),
        )
        submission.refresh_from_db()
        self.assertEqual(submission.status, 'graded')
        self.assertEqual(submission.score, 92)
        self.assertEqual(submission.teacher_feedback, 'Yaxshi bajarilgan.')
        self.assertEqual(submission.graded_by, self.teacher)

        self.client.force_login(self.student)
        profile_response = self.client.get(reverse('profile'))
        self.assertEqual(profile_response.status_code, 200)
        self.assertContains(profile_response, '92/100')
        self.assertContains(profile_response, 'Yaxshi bajarilgan.')
        self.assertContains(profile_response, self.project.title)

    def test_other_teacher_cannot_view_or_grade_project_submission(self):
        submission = CourseProjectSubmission.objects.create(
            project=self.project,
            student=self.student,
            source_code='int main() { return 0; }',
            stdout='Private output',
        )
        other_teacher = User.objects.create_user(
            username='unauthorized_project_teacher',
            password='password',
        )
        other_profile, _ = UserProfile.objects.get_or_create(user=other_teacher)
        other_profile.role = 'teacher'
        other_profile.save()
        other_teacher.userprofile.role = 'teacher'
        other_teacher.userprofile.save()
        self.client.force_login(other_teacher)

        list_response = self.client.get(
            reverse('teacher_project_submissions', args=[self.project.id]),
        )
        grade_response = self.client.post(
            reverse(
                'teacher_grade_project_submission',
                args=[submission.id],
            ),
            {'score': '100', 'teacher_feedback': ''},
        )

        self.assertRedirects(list_response, '/')
        self.assertRedirects(grade_response, '/')
        submission.refresh_from_db()
        self.assertEqual(submission.status, 'pending')
        self.assertIsNone(submission.score)


class EBookLibraryTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="library_teacher",
            password="password",
        )
        self.teacher_profile, _ = UserProfile.objects.get_or_create(
            user=self.teacher,
        )
        self.teacher_profile.role = "teacher"
        self.teacher_profile.save()

    def test_public_library_only_lists_published_books(self):
        EBook.objects.create(
            title="Ochiq kitob",
            file="ebooks/open.pdf",
            is_published=True,
        )
        EBook.objects.create(
            title="Yopiq kitob",
            file="ebooks/private.pdf",
            is_published=False,
        )

        response = self.client.get(reverse("library"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ochiq kitob")
        self.assertNotContains(response, "Yopiq kitob")

    def test_book_form_rejects_non_pdf_content(self):
        upload = SimpleUploadedFile(
            "not-a-book.pdf",
            b"not a PDF",
            content_type="application/pdf",
        )

        form = EBookForm(
            data={
                "title": "Noto‘g‘ri fayl",
                "author": "",
                "description": "",
                "is_published": "on",
            },
            files={"file": upload},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("file", form.errors)

    def test_teacher_only_sees_and_edits_own_books(self):
        owned_book = EBook.objects.create(
            title="O‘zimning kitobim",
            file="ebooks/owned.pdf",
            created_by=self.teacher,
        )
        other_book = EBook.objects.create(
            title="Boshqa o‘qituvchi kitobi",
            file="ebooks/other.pdf",
            created_by=User.objects.create_user(
                username="other_library_teacher",
            ),
        )
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("teacher_ebooks"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "O‘zimning kitobim")
        self.assertNotContains(response, "Boshqa o‘qituvchi kitobi")
        self.assertEqual(
            self.client.get(
                reverse("teacher_ebook_edit", args=[other_book.id]),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("teacher_ebook_edit", args=[owned_book.id]),
            ).status_code,
            200,
        )

    def test_unpublished_book_cannot_be_opened(self):
        book = EBook.objects.create(
            title="Qoralama",
            file="ebooks/draft.pdf",
            is_published=False,
        )

        response = self.client.post(
            reverse("ebook_detail", args=[book.id]),
        )

        self.assertEqual(response.status_code, 404)

        with tempfile.TemporaryDirectory() as media_root:
            ebook_directory = os.path.join(media_root, "ebooks")
            os.makedirs(ebook_directory)
            with open(
                os.path.join(ebook_directory, "draft.pdf"),
                "wb",
            ) as pdf_file:
                pdf_file.write(b"%PDF-1.4\n")

            with override_settings(MEDIA_ROOT=media_root):
                media_response = self.client.get(
                    reverse(
                        "serve_media",
                        kwargs={"path": "ebooks/draft.pdf"},
                    ),
                )

        self.assertEqual(media_response.status_code, 404)


class TeacherLessonResourceTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='lesson_resource_teacher',
            password='password',
        )
        profile, _ = UserProfile.objects.get_or_create(user=self.teacher)
        profile.role = 'teacher'
        profile.save()
        self.teacher.userprofile.role = 'teacher'
        self.teacher.userprofile.save()
        self.course = Course.objects.create(
            title='Darslik kursi',
            description='',
            image='courses/lesson-resource.jpg',
            teacher=self.teacher,
        )
        self.client.force_login(self.teacher)

    def test_teacher_can_create_video_lesson_and_embed_youtube(self):
        response = self.client.post(
            reverse('teacher_lesson_add', args=[self.course.id]),
            {
                'title': 'Video dars',
                'lesson_type': 'video',
                'video_url': 'https://youtu.be/dQw4w9WgXcQ',
                'order': '1',
                'content': '',
                'qr_image': '',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse('teacher_course_detail', args=[self.course.id]),
        )
        lesson = Lesson.objects.get(course=self.course)
        self.assertEqual(lesson.lesson_type, 'video')
        lesson_response = self.client.get(
            reverse('lesson_detail', args=[lesson.id]),
        )
        self.assertContains(
            lesson_response,
            'src="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0"',
        )

    def test_teacher_can_upload_and_render_pdf_lesson(self):
        upload = SimpleUploadedFile(
            'lesson.pdf',
            b'%PDF-1.4\nlesson content',
            content_type='application/pdf',
        )

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse('teacher_lesson_add', args=[self.course.id]),
                    {
                        'title': 'PDF dars',
                        'lesson_type': 'pdf',
                        'video_url': '',
                        'order': '1',
                        'content': '',
                        'qr_image': '',
                        'pdf_file': upload,
                    },
                )

                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    response.url,
                    reverse('teacher_course_detail', args=[self.course.id]),
                )
                lesson = Lesson.objects.get(course=self.course)
                self.assertEqual(lesson.lesson_type, 'pdf')
                self.assertTrue(lesson.pdf_file.name.endswith('lesson.pdf'))

                lesson_response = self.client.get(
                    reverse('lesson_detail', args=[lesson.id]),
                )

        self.assertContains(lesson_response, 'PDF darslik')
        self.assertContains(lesson_response, 'data-track-progress="false"')
        self.assertContains(lesson_response, 'lesson_pdfs/lesson.pdf')

    def test_teacher_can_switch_lesson_type_to_pdf_without_reuploading(self):
        lesson = Lesson.objects.create(
            course=self.course,
            title='O‘zgartiriladigan dars',
            video_url='https://youtu.be/dQw4w9WgXcQ',
            content='',
            pdf_file='lesson_pdfs/existing.pdf',
        )

        response = self.client.post(
            reverse('teacher_lesson_edit', args=[lesson.id]),
            {
                'title': lesson.title,
                'lesson_type': 'pdf',
                'video_url': '',
                'order': '1',
                'content': '',
                'qr_image': '',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse('teacher_course_detail', args=[self.course.id]),
        )
        lesson.refresh_from_db()
        self.assertEqual(lesson.lesson_type, 'pdf')
        self.assertEqual(lesson.pdf_file.name, 'lesson_pdfs/existing.pdf')

    def test_switching_existing_pdf_guide_to_video_updates_both_views(self):
        lesson = Lesson.objects.create(
            course=self.course,
            title='Mavjud PDF dars',
            content='',
        )
        student = User.objects.create_user(username='lesson_video_student')
        CourseEnrollment.objects.create(
            student=student, course=self.course, status='approved',
        )

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                material = LessonMaterial.objects.create(
                    lesson=lesson,
                    title='Eski PDF qo‘llanma',
                    file=SimpleUploadedFile('old.pdf', b'%PDF-1.4\n'),
                )
                response = self.client.post(
                    reverse('teacher_lesson_edit', args=[lesson.id]),
                    {
                        'title': lesson.title,
                        'lesson_type': 'video',
                        'video_url': 'https://youtu.be/dQw4w9WgXcQ',
                        'order': '1',
                        'content': '',
                        'qr_image': '',
                    },
                )
                self.assertEqual(response.status_code, 302)
                lesson.refresh_from_db()
                self.assertEqual(lesson.lesson_type, 'video')
                self.assertEqual(
                    lesson.video_url, 'https://youtu.be/dQw4w9WgXcQ',
                )
                for user in (self.teacher, student):
                    with self.subTest(user=user.username):
                        self.client.force_login(user)
                        lesson_response = self.client.get(
                            reverse('lesson_detail', args=[lesson.id]),
                        )
                        self.assertContains(
                            lesson_response,
                            'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ',
                        )
                        self.assertNotContains(lesson_response, 'data-guide-reader')
                        self.assertFalse(lesson_response.context['enforce_guide_read'])

                quiz = Quiz.objects.create(lesson=lesson, title='Video testi')
                self.client.force_login(student)
                response = self.client.get(reverse('quiz:quiz_start', args=[quiz.id]))
                attempt = QuizAttempt.objects.get(user=student, quiz=quiz)
                self.assertRedirects(
                    response, reverse('quiz:quiz_play', args=[attempt.id]),
                    fetch_redirect_response=False,
                )
                self.assertTrue(LessonMaterial.objects.filter(pk=material.pk).exists())
                self.client.force_login(self.teacher)
                response = self.client.post(
                    reverse('teacher_lesson_edit', args=[lesson.id]),
                    {
                        'title': lesson.title,
                        'lesson_type': 'pdf',
                        'video_url': lesson.video_url,
                        'order': '1',
                        'content': '',
                        'qr_image': '',
                    },
                )
                self.assertEqual(response.status_code, 302)
                lesson.refresh_from_db()
                self.assertEqual(lesson.lesson_type, 'pdf')
                self.client.force_login(student)
                lesson_response = self.client.get(
                    reverse('lesson_detail', args=[lesson.id]),
                )
                self.assertContains(lesson_response, 'data-guide-reader')
                self.assertTrue(lesson_response.context['enforce_guide_read'])
                self.assertNotContains(lesson_response, 'youtube-nocookie.com/embed/')

    def test_pdf_lesson_form_rejects_non_pdf_upload(self):
        upload = SimpleUploadedFile(
            'lesson.pdf',
            b'not a PDF',
            content_type='application/pdf',
        )
        form = TeacherLessonForm(
            data={
                'title': 'Noto‘g‘ri PDF',
                'lesson_type': 'pdf',
                'video_url': '',
                'order': '1',
                'content': '',
                'qr_image': '',
            },
            files={'pdf_file': upload},
        )

        self.assertFalse(form.is_valid())
        self.assertIn('pdf_file', form.errors)


class AssignmentEditorTests(TestCase):
    def test_splits_title_and_preserves_safe_code_and_math_content(self):
        title, description = split_assignment_editor_content(
            "<h2>Hisoblang: ∑</h2>"
            "<p><strong>x² + y²</strong> ni toping.</p>"
            "<pre><code class=\"language-python\">print(1 + 1)</code></pre>"
        )

        self.assertEqual(title, "Hisoblang: ∑")
        self.assertIn("<strong>x² + y²</strong>", description)
        self.assertIn('class="language-python"', description)

    def test_removes_unsafe_markup_and_javascript_links(self):
        title, description = split_assignment_editor_content(
            "<h2>Vazifa</h2>"
            "<p onclick=\"alert(1)\">Xavfsiz matn</p>"
            "<script>alert(2)</script>"
            "<a href=\"javascript:alert(3)\">havola</a>"
        )

        self.assertEqual(title, "Vazifa")
        self.assertIn("Xavfsiz matn", description)
        self.assertNotIn("onclick", description)
        self.assertNotIn("<script", description)
        self.assertNotIn("alert(2)", description)
        self.assertNotIn("javascript:", description)

    def test_accepts_first_paragraph_as_title_and_requires_description(self):
        self.assertEqual(
            split_assignment_editor_content("<p>Nomi</p><p>Sharti</p>"),
            ("Nomi", "<p>Sharti</p>"),
        )
        with self.assertRaises(AssignmentEditorError):
            split_assignment_editor_content("<h2>Nomi</h2>")

    def test_preserves_pasted_images_and_safe_formatting(self):
        title, description = split_assignment_editor_content(
            "<h2>Chizma</h2>"
            "<figure class=\"image\">"
            "<img src=\"/media/assignment_images/chizma.png\" "
            "alt=\"Diagramma\" width=\"320\">"
            "</figure>"
            "<p style=\"color: rgb(255, 0, 0); "
            "background-image: url(javascript:alert(1))\">Matn</p>"
        )

        self.assertEqual(title, "Chizma")
        self.assertIn('src="/media/assignment_images/chizma.png"', description)
        self.assertIn('alt="Diagramma"', description)
        self.assertIn("color: rgb(255, 0, 0)", description)
        self.assertNotIn("background-image", description)

    def test_accepts_an_image_as_the_entire_assignment_description(self):
        title, description = split_assignment_editor_content(
            '<h2>Chizma</h2><figure class="image">'
            '<img src="/media/assignment_images/chizma.png" alt="Chizma">'
            "</figure>"
        )

        self.assertEqual(title, "Chizma")
        self.assertIn("<img", description)

    def test_preserves_sample_editor_headings_highlights_and_table_formatting(self):
        title, description = split_assignment_editor_content(
            '<h1>Jadval</h1><p><mark class="marker-yellow">Muhim</mark></p>'
            '<figure class="table"><table style="width: 80%; '
            'border-style: solid; border-width: 1px; '
            'border-color: hsl(0, 0%, 0%)"><tbody><tr>'
            '<td style="background-color: #fff; vertical-align: middle">'
            'Qiymat</td></tr></tbody></table></figure>'
        )

        self.assertEqual(title, "Jadval")
        self.assertIn('<mark class="marker-yellow">', description)
        self.assertIn("width: 80%", description)
        self.assertIn("border-color: hsl(0, 0%, 0%)", description)
        self.assertIn("background-color: #fff", description)

    def test_rejects_embedded_data_image(self):
        cleaned = sanitize_assignment_html(
            '<img src="data:image/svg+xml,<svg onload=alert(1)>">'
        )

        self.assertNotIn("<img", cleaned)

    def test_discards_malformed_link_and_image_urls(self):
        cleaned = sanitize_assignment_html(
            '<a href="http://[">havola</a><img src="http://[">'
        )

        self.assertIn("havola", cleaned)
        self.assertNotIn("href=", cleaned)
        self.assertNotIn("<img", cleaned)


class AssignmentImageUploadTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="assignment_image_admin",
            email="assignment-image-admin@example.com",
            password="password",
        )
        self.client.force_login(self.admin)

    def test_uploads_a_valid_png_to_assignment_media(self):
        image_bytes = io.BytesIO()
        Image.new("RGB", (4, 4), color="red").save(image_bytes, format="PNG")
        image_bytes.seek(0)
        upload = SimpleUploadedFile(
            "diagram.png",
            image_bytes.read(),
            content_type="image/png",
        )

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("assignment_image_upload"),
                    {"upload": upload},
                )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.json()["url"].startswith(
                "/media/assignment_images/"
            )
        )

    def test_rejects_non_image_upload(self):
        upload = SimpleUploadedFile(
            "not-an-image.txt",
            b"not an image",
            content_type="text/plain",
        )

        response = self.client.post(
            reverse("assignment_image_upload"),
            {"upload": upload},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())


@override_settings(
    ALLOWED_HOSTS=["stanfordeduai.uz", "www.stanfordeduai.uz"]
)
class CanonicalDomainMiddlewareTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.get_response = Mock(return_value=HttpResponse("ok"))
        self.middleware = CanonicalDomainMiddleware(self.get_response)

    def test_root_domain_redirects_to_https_www_preserving_path_and_query(self):
        request = self.factory.get(
            "/courses/?search=python",
            HTTP_HOST="stanfordeduai.uz",
        )

        response = self.middleware(request)

        self.assertEqual(response.status_code, 301)
        self.assertEqual(
            response["Location"],
            "https://www.stanfordeduai.uz/courses/?search=python",
        )
        self.get_response.assert_not_called()

    def test_www_domain_is_not_redirected(self):
        request = self.factory.get(
            "/courses/",
            HTTP_HOST="www.stanfordeduai.uz",
        )

        response = self.middleware(request)

        self.assertEqual(response.status_code, 200)
        self.get_response.assert_called_once_with(request)


class AssignmentScorePercentageTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='percentage_teacher',
            password='password',
        )
        self.student = User.objects.create_user(
            username='percentage_student',
            password='password',
        )
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Percentage course',
            description='',
            image='courses/percentage.png',
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title='Percentage lesson',
            video_url='https://example.com/video',
            content='',
        )

    def test_assignment_score_is_normalized_to_percentage(self):
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Quizme topshirig‘i',
            description='',
            score=5,
        )
        submission = AssignmentSubmission.objects.create(
            assignment=assignment,
            student=self.student,
            score=4,
            status='checked',
        )

        self.assertEqual(normalize_assignment_score(submission), 80)

    def test_average_assignment_percentage_supports_different_max_scores(self):
        first = Assignment.objects.create(
            lesson=self.lesson,
            title='Besh ballik',
            description='',
            score=5,
        )
        second = Assignment.objects.create(
            lesson=self.lesson,
            title='Besh ballik emas',
            description='',
            score=10,
        )
        submissions = [
            AssignmentSubmission(
                assignment=first,
                student=self.student,
                score=5,
                status='checked',
            ),
            AssignmentSubmission(
                assignment=second,
                student=self.student,
                score=5,
                status='checked',
            ),
        ]

        self.assertEqual(
            average_assignment_percentage(submissions),
            75,
        )


class CertificateEligibilityTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='certificate_teacher',
            password='password',
        )
        self.student = User.objects.create_user(
            username='certificate_student',
            password='password',
        )
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Python Dasturlash',
            description='Python asoslari',
            image='courses/python.png',
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title='O‘zgaruvchilar',
            video_url='https://example.com/video',
            content='',
        )

    def test_certificate_reward_points_default_to_ten(self):
        certificate = Certificate.objects.create(
            user=self.student,
            course=self.course,
            certificate_id='SFAI-CERTIFICATE-REWARD-TEST',
            score=90,
        )

        self.assertEqual(certificate.reward_points, 10)

    def test_completed_course_is_eligible_for_certificate(self):
        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        LessonProgress.objects.create(
            user=self.student,
            lesson=self.lesson,
            completed=True,
            score=100,
        )
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Python test',
            passing_score=80,
            time_limit=30,
            is_active=True,
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            is_passed=True,
            percentage=90,
            score=9,
        )
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Python topshirig‘i',
            description='',
            score=5,
        )
        AssignmentSubmission.objects.create(
            assignment=assignment,
            student=self.student,
            score=4,
            status='checked',
        )

        status = get_course_certificate_status(
            self.student,
            self.course,
        )

        self.assertTrue(status["eligible"])
        self.assertEqual(status["lesson_count"], 1)
        self.assertEqual(status["completed_lesson_count"], 1)
        self.assertGreaterEqual(status["score"], 80)


class AcademicDisciplinePenaltyTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='discipline_teacher',
            password='password',
        )
        self.student = User.objects.create_user(
            username='discipline_student',
            password='password',
        )
        teacher_profile, _ = UserProfile.objects.get_or_create(
            user=self.teacher
        )
        teacher_profile.role = 'teacher'
        teacher_profile.save()
        student_profile, _ = UserProfile.objects.get_or_create(
            user=self.student
        )
        student_profile.role = 'student'
        student_profile.class_name = '10-A'
        student_profile.save()
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Test kurs',
            description='Test mavzu',
            image='courses/test.png',
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title='Test dars',
            video_url='https://example.com/video',
            content='',
        )
        self.schedule = ClassSchedule.objects.create(
            teacher=self.teacher,
            course=self.course,
            weekday=1,
            period=1,
            subject='Matematika',
            class_name='10-A',
            lesson=self.lesson,
        )

    def test_five_missed_assignments_and_other_failures_apply_only_three_points(self):
        Quiz.objects.create(
            lesson=self.lesson,
            title='Bir dars testi',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        for number in range(5):
            Assignment.objects.create(
                lesson=self.lesson,
                title=f'Masala {number + 1}',
                description='',
                score=5,
                schedule=self.schedule,
                deadline=timezone.now() - timedelta(days=1),
            )

        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertTrue(status["penalty_applied"])
        self.assertEqual(status["penalty_points"], 3)
        self.assertEqual(status['missed_deadline_count'], 5)
        self.assertIn("Testlarning 50% mezoni bajarilmadi", status["reason"])
        self.assertIn("Kamida 2 ta masala ishlanmadi", status["reason"])
        self.assertIn("Jami -3 ball", status["reason"])
        penalty = recompute_lesson_discipline_penalty(
            self.student,
            self.lesson,
        )
        self.assertEqual(penalty.penalty_points, 3)
        self.assertEqual(
            AcademicDisciplinePenalty.objects.filter(
                user=self.student,
                lesson=self.lesson,
                is_active=True,
            ).count(),
            1,
        )

    def test_missing_assignment_requirement_without_missed_deadline_has_no_penalty(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Bir dars testi',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            is_passed=True,
            percentage=50,
            score=5,
        )
        assignments = [
            Assignment.objects.create(
                lesson=self.lesson,
                title=f'Masala {number}',
                description='',
                score=5,
            )
            for number in range(4)
        ]
        AssignmentSubmission.objects.create(
            assignment=assignments[0],
            student=self.student,
            score=5,
            status='checked',
        )

        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertEqual(status['required_assignment_count'], 2)
        self.assertEqual(status['solved_assignment_count'], 1)
        self.assertFalse(status['penalty_applied'])
        self.assertEqual(status['penalty_points'], 0)

    def test_lesson_without_tests_or_assignments_has_no_discipline_penalty(self):
        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertFalse(status['penalty_applied'])
        self.assertEqual(status['penalty_points'], 0)

    def test_student_assignments_page_shows_one_combined_lesson_penalty(self):
        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        Quiz.objects.create(
            lesson=self.lesson,
            title='Bir dars testi',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Muddati o‘tgan masala',
            description='',
            schedule=self.schedule,
            deadline=timezone.now() - timedelta(days=1),
        )
        self.client.force_login(self.student)

        response = self.client.get(reverse('student_assignments'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Akademik jarimalar')
        self.assertContains(response, assignment.title)
        self.assertContains(response, '-3 ball')

    def test_student_assignment_button_opens_selected_lesson_task(self):
        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Darsdagi vazifa',
            description='Topshiriq tavsifi',
        )
        self.client.force_login(self.student)
        lesson_url = reverse('lesson_detail', args=[self.lesson.id])

        assignments_response = self.client.get(
            reverse('student_assignments')
        )

        self.assertContains(
            assignments_response,
            f'href="{lesson_url}?assignment={assignment.id}#assignments"',
        )

        lesson_response = self.client.get(
            lesson_url,
            {'assignment': assignment.id},
        )

        self.assertEqual(lesson_response.status_code, 200)
        self.assertEqual(
            lesson_response.context['initial_assignment_id'],
            str(assignment.id),
        )
        self.assertTrue(lesson_response.context['assignment_open_notice'])
        self.assertContains(
            lesson_response,
            'Vazifani shu sahifadagi “Vazifalar” bo‘limida bajaring.',
        )

    def test_50_percent_quiz_and_assignments_do_not_apply_penalty(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Bir dars testi',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            is_passed=True,
            percentage=50,
            score=5,
        )

        assignments = []
        for number in range(4):
            assignments.append(
                Assignment.objects.create(
                    lesson=self.lesson,
                    title=f'Masala {number + 1}',
                    description='',
                    score=5,
                )
            )
        for assignment in assignments[:2]:
            AssignmentSubmission.objects.create(
                assignment=assignment,
                student=self.student,
                score=3,
                status='checked',
            )

        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertFalse(status["penalty_applied"])
        self.assertEqual(status["penalty_points"], 0)

    def test_quiz_below_50_alone_does_not_apply_combined_penalty(self):
        Quiz.objects.create(
            lesson=self.lesson,
            title='Quiz',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        assignments = [
            Assignment.objects.create(
                lesson=self.lesson,
                title=f'Masala {number}',
                description='',
                score=5,
            )
            for number in range(1, 3)
        ]
        for assignment in assignments:
            AssignmentSubmission.objects.create(
                assignment=assignment,
                student=self.student,
                status='checked',
                score=3,
            )

        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertFalse(status["penalty_applied"])
        self.assertEqual(status["penalty_points"], 0)

    def test_missing_assignment_requirement_alone_does_not_apply_combined_penalty(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Quiz',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            is_passed=True,
            percentage=50,
            score=5,
        )
        for number in range(1, 3):
            Assignment.objects.create(
                lesson=self.lesson,
                title=f'Masala {number}',
                description='',
                score=5,
            )

        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertFalse(status["penalty_applied"])
        self.assertEqual(status["penalty_points"], 0)

    def test_missed_deadline_alone_does_not_apply_combined_penalty(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Quiz',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            is_passed=True,
            percentage=50,
            score=5,
        )
        deadline = timezone.now() - timedelta(days=1)
        assignments = [
            Assignment.objects.create(
                lesson=self.lesson,
                title=f'Masala {number}',
                description='',
                score=5,
                schedule=self.schedule,
                deadline=deadline,
            )
            for number in range(2)
        ]
        for assignment in assignments:
            submission = AssignmentSubmission.objects.create(
                assignment=assignment,
                student=self.student,
                status='checked',
                score=5,
            )
            AssignmentSubmission.objects.filter(id=submission.id).update(
                created_at=deadline + timedelta(minutes=1),
            )

        status = get_lesson_discipline_status(
            self.student,
            self.lesson,
        )

        self.assertEqual(status['missed_deadline_count'], 2)
        self.assertTrue(status['quiz_requirement_met'])
        self.assertTrue(status['assignment_requirement_met'])
        self.assertFalse(status['penalty_applied'])
        self.assertEqual(status['penalty_points'], 0)

    def test_dismissed_penalty_stays_cleared_until_requirements_are_met(self):
        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Quiz',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        deadline = timezone.now() - timedelta(hours=1)
        assignments = [
            Assignment.objects.create(
                lesson=self.lesson,
                title=f'Masala {number}',
                description='',
                score=5,
                schedule=self.schedule,
                deadline=deadline,
            )
            for number in range(2)
        ]
        penalty = AcademicDisciplinePenalty.objects.create(
            user=self.student,
            lesson=self.lesson,
            is_active=False,
            is_dismissed=True,
        )

        self.assertIsNone(
            recompute_lesson_discipline_penalty(self.student, self.lesson)
        )
        penalty.refresh_from_db()
        self.assertTrue(penalty.is_dismissed)
        self.assertFalse(penalty.is_active)

        attempt = QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            is_passed=True,
            percentage=50,
            score=5,
        )
        submissions = []
        for assignment in assignments:
            submission = AssignmentSubmission.objects.create(
                assignment=assignment,
                student=self.student,
                status='checked',
                score=5,
            )
            AssignmentSubmission.objects.filter(id=submission.id).update(
                created_at=deadline - timedelta(minutes=1),
            )
            submissions.append(submission)
        self.assertIsNone(
            recompute_lesson_discipline_penalty(self.student, self.lesson)
        )
        penalty.refresh_from_db()
        self.assertFalse(penalty.is_dismissed)
        self.assertFalse(penalty.is_active)

        attempt.delete()
        for submission in submissions:
            submission.delete()
        self.assertIsNotNone(
            recompute_lesson_discipline_penalty(self.student, self.lesson)
        )
        penalty.refresh_from_db()
        self.assertTrue(penalty.is_active)

    def test_teacher_can_clear_and_export_discipline_penalties(self):
        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        Quiz.objects.create(
            lesson=self.lesson,
            title='Bajarilmagan test',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        Assignment.objects.create(
            lesson=self.lesson,
            title='Jadvaldagi muddatli masala',
            description='',
            score=5,
            schedule=self.schedule,
            deadline=timezone.now() - timedelta(days=1),
        )
        penalty = AcademicDisciplinePenalty.objects.create(
            user=self.student,
            lesson=self.lesson,
            penalty_points=3,
            reason='Test bajarilmadi.',
        )
        self.client.force_login(self.teacher)

        export_response = self.client.get(
            reverse('teacher_statistics_export')
        )
        self.assertEqual(export_response.status_code, 200)
        self.assertEqual(
            export_response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet',
        )
        with zipfile.ZipFile(io.BytesIO(export_response.content)) as workbook:
            worksheet = workbook.read('xl/worksheets/sheet1.xml')
        self.assertIn(b'discipline_student', worksheet)
        self.assertIn(b'Testlarning 50%', worksheet)

        clear_response = self.client.post(
            reverse('teacher_statistics'),
            {'action': 'clear_discipline'},
        )
        self.assertRedirects(
            clear_response,
            reverse('teacher_statistics'),
        )
        penalty.refresh_from_db()
        self.assertFalse(penalty.is_active)
        self.assertTrue(penalty.is_dismissed)
        statistics_page = self.client.get(reverse('teacher_statistics'))
        self.assertEqual(statistics_page.context['discipline_rows'], [])

    def test_teacher_statistics_filters_and_exports_selected_class(self):
        CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            status='approved',
        )
        student_profile = self.student.userprofile
        student_profile.club_memberships = 'IT'
        student_profile.save()
        other_student = User.objects.create_user(
            username='other_discipline_student',
            password='password',
        )
        other_profile, _ = UserProfile.objects.get_or_create(
            user=other_student
        )
        other_profile.role = 'student'
        other_profile.class_name = '11-A'
        other_profile.club_memberships = 'Robototexnika'
        other_profile.save()
        other_course = Course.objects.create(
            teacher=self.teacher,
            title='Boshqa kurs',
            description='',
            image='courses/other.png',
        )
        other_lesson = Lesson.objects.create(
            course=other_course,
            title='Boshqa dars',
            video_url='https://example.com/other-video',
            content='',
        )
        other_schedule = ClassSchedule.objects.create(
            teacher=self.teacher,
            course=other_course,
            weekday=1,
            period=2,
            subject='Matematika',
            class_name='11-A',
            lesson=other_lesson,
        )
        Quiz.objects.create(
            lesson=other_lesson,
            title='Bajarilmagan boshqa test',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        Assignment.objects.create(
            lesson=other_lesson,
            title='Boshqa jadval masalasi',
            description='',
            score=5,
            schedule=other_schedule,
            target_class_name='11-A',
            deadline=timezone.now() - timedelta(days=1),
        )
        CourseEnrollment.objects.create(
            student=other_student,
            course=other_course,
            status='approved',
        )
        student_penalty = AcademicDisciplinePenalty.objects.create(
            user=self.student,
            lesson=self.lesson,
            penalty_points=3,
            reason='Test bajarilmadi.',
        )
        Quiz.objects.create(
            lesson=self.lesson,
            title='Bajarilmagan test',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        ClassSchedule.objects.create(
            teacher=self.teacher,
            course=self.course,
            weekday=1,
            period=2,
            subject='Matematika',
            class_name='10-A',
            lesson=self.lesson,
        )
        schedule = ClassSchedule.objects.get(
            course=self.course,
            period=2,
        )
        deadline_assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Muddati o‘tgan vazifa',
            description='',
            score=5,
            schedule=schedule,
            target_class_name='10-A',
            deadline=timezone.now() - timedelta(days=1),
        )
        deadline_penalty = AssignmentDeadlinePenalty.objects.create(
            student=self.student,
            assignment=deadline_assignment,
        )
        self.assertIsNone(
            recompute_assignment_deadline_penalty(
                self.student,
                deadline_assignment,
            )
        )
        other_deadline_assignment = Assignment.objects.create(
            lesson=other_lesson,
            title='Boshqa muddatli vazifa',
            description='',
            score=5,
            schedule=other_schedule,
            target_class_name='11-A',
            deadline=timezone.now() - timedelta(days=1),
        )
        other_deadline_penalty = AssignmentDeadlinePenalty.objects.create(
            student=other_student,
            assignment=other_deadline_assignment,
        )
        other_penalty = AcademicDisciplinePenalty.objects.create(
            user=other_student,
            lesson=other_lesson,
            penalty_points=1,
            reason='Test bajarilmadi.',
        )
        self.client.force_login(self.teacher)

        course_response = self.client.get(
            reverse('teacher_statistics'),
            {'course_id': str(self.course.id)},
        )
        self.assertEqual(len(course_response.context['discipline_rows']), 1)
        self.assertEqual(
            course_response.context['discipline_rows'][0]['student'],
            self.student,
        )

        club_response = self.client.get(
            reverse('teacher_statistics'),
            {'club_memberships': 'IT'},
        )
        self.assertEqual(len(club_response.context['discipline_rows']), 1)
        self.assertEqual(
            club_response.context['discipline_rows'][0]['student'],
            self.student,
        )

        response = self.client.get(
            reverse('teacher_statistics'),
            {
                'class_name': '10-A',
                'course_id': str(self.course.id),
                'club_memberships': 'IT',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['filters']['class_name'], '10-A')
        self.assertEqual(len(response.context['discipline_rows']), 1)
        self.assertEqual(
            response.context['discipline_rows'][0]['student'],
            self.student,
        )
        self.assertContains(response, '11-A')

        export_response = self.client.get(
            reverse('teacher_statistics_export'),
            {
                'class_name': '10-A',
                'course_id': str(self.course.id),
                'club_memberships': 'IT',
            },
        )
        with zipfile.ZipFile(io.BytesIO(export_response.content)) as workbook:
            worksheet = workbook.read('xl/worksheets/sheet1.xml')
        self.assertIn(b'discipline_student', worksheet)
        self.assertNotIn(b'other_discipline_student', worksheet)

        clear_response = self.client.post(
            reverse('teacher_statistics'),
            {
                'action': 'clear_discipline',
                'class_name': '10-A',
                'course_id': str(self.course.id),
                'club_memberships': 'IT',
            },
        )
        self.assertEqual(clear_response.status_code, 302)
        self.assertIn('course_id=', clear_response.url)
        student_penalty.refresh_from_db()
        deadline_penalty.refresh_from_db()
        other_penalty.refresh_from_db()
        other_deadline_penalty.refresh_from_db()
        self.assertFalse(student_penalty.is_active)
        self.assertTrue(student_penalty.is_dismissed)
        self.assertFalse(deadline_penalty.is_active)
        self.assertFalse(deadline_penalty.is_dismissed)
        self.assertTrue(other_penalty.is_active)
        self.assertTrue(other_deadline_penalty.is_active)
        self.assertFalse(other_deadline_penalty.is_dismissed)


class RankingRewardCampaignTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='reward_teacher',
            password='password',
        )
        teacher_profile, _ = UserProfile.objects.get_or_create(
            user=self.teacher,
        )
        teacher_profile.role = 'teacher'
        teacher_profile.save()
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Reyting kursi',
            description='',
            image='courses/reward.png',
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title='Reyting darsi',
            video_url='https://example.com/video',
            content='',
        )
        self.students = []
        for number in range(1, 7):
            student = User.objects.create_user(
                username=f'reward_student_{number}',
                password='password',
            )
            profile = student.userprofile
            profile.class_name = '10-A'
            profile.save()
            CourseEnrollment.objects.create(
                student=student,
                course=self.course,
                status='approved',
            )
            self.students.append(student)

        quiz = Quiz.objects.create(
            lesson=self.lesson,
            title='Reyting testi',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        for index, student in enumerate(self.students):
            percentage = 100 - index * 10
            QuizAttempt.objects.create(
                user=student,
                quiz=quiz,
                status='submitted',
                is_passed=percentage >= 50,
                percentage=percentage,
                score=percentage,
                finished_at=timezone.now() - timedelta(days=1),
            )
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Haftalik vazifa',
            description='',
            score=100,
        )
        for student, score in zip(
            self.students[:5],
            (80, 95, 60, 100, 70),
        ):
            submission = AssignmentSubmission.objects.create(
                assignment=assignment,
                student=student,
                score=score,
                status='checked',
            )
            AssignmentSubmission.objects.filter(id=submission.id).update(
                created_at=timezone.now() - timedelta(days=1),
            )

    def test_completed_campaign_rewards_exactly_top_five(self):
        end_at = timezone.now()
        campaign = RankingRewardCampaign.objects.create(
            course=self.course,
            teacher=self.teacher,
            target_class_name='10-A',
            start_at=end_at - timedelta(days=7),
            end_at=end_at,
            status='active',
        )

        ranking = process_ranking_reward_campaign(campaign)

        self.assertEqual(len(ranking), 5)
        self.assertEqual(ranking[0]['student'], self.students[0])
        self.assertEqual(ranking[0]['score'], 92)
        self.assertNotIn(
            self.students[5],
            [row['student'] for row in ranking],
        )
        self.assertEqual(campaign.awards.count(), 5)
        self.assertTrue(
            all(award.reward_points == 2 for award in campaign.awards.all())
        )

    def test_ranking_combines_tests_and_ignores_other_classes_assignments(self):
        now = timezone.now()
        campaign = RankingRewardCampaign.objects.create(
            course=self.course,
            teacher=self.teacher,
            target_class_name='10-A',
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=1),
        )
        student = self.students[5]
        QuizAttempt.objects.filter(
            user=student,
            quiz__lesson__course=self.course,
        ).update(finished_at=now)
        same_class_assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='10-A vazifasi',
            description='',
            score=100,
            target_class_name='10-a',
        )
        other_class_assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='11-A vazifasi',
            description='',
            score=100,
            target_class_name='11-A',
        )
        for assignment, score in (
            (same_class_assignment, 100),
            (other_class_assignment, 0),
        ):
            submission = AssignmentSubmission.objects.create(
                assignment=assignment,
                student=student,
                score=score,
                status='checked',
            )
            AssignmentSubmission.objects.filter(id=submission.id).update(
                created_at=now,
            )

        ranking = calculate_course_ranking(campaign)
        student_result = next(
            row for row in ranking if row['student'] == student
        )

        self.assertEqual(student_result['score'], 70)

    def test_quiz_only_student_is_ranked_within_campaign_dates(self):
        now = timezone.now()
        campaign = RankingRewardCampaign.objects.create(
            course=self.course,
            teacher=self.teacher,
            target_class_name='10-A',
            start_at=now - timedelta(hours=1),
            end_at=now + timedelta(hours=1),
        )
        quiz_attempts = QuizAttempt.objects.filter(
            quiz__lesson__course=self.course,
        )
        quiz_attempts.update(
            status='submitted',
            percentage=0,
            finished_at=now,
        )
        quiz_attempts.filter(user=self.students[5]).update(
            percentage=50,
        )
        quiz_attempts.filter(user=self.students[4]).update(
            finished_at=now - timedelta(hours=2),
        )

        ranking = calculate_course_ranking(campaign)

        self.assertEqual(ranking[0]['student'], self.students[5])
        self.assertEqual(ranking[0]['score'], 50)

    def test_campaign_uses_teacher_selected_duration(self):
        self.client.force_login(self.teacher)
        start_at = timezone.localtime(
            timezone.now() + timedelta(days=2)
        ).replace(second=0, microsecond=0)
        start_value = start_at.strftime('%Y-%m-%dT%H:%M')
        url = reverse(
            'start_ranking_reward_campaign',
            args=[self.course.id],
        )
        selected_duration = timedelta(days=3, hours=5)
        response = self.client.post(
            url,
            {
                'target_class_name': '10-A',
                'start_at': start_value,
                'end_at': (
                    start_at + selected_duration
                ).strftime('%Y-%m-%dT%H:%M'),
            },
        )

        self.assertEqual(response.status_code, 302)
        campaign = RankingRewardCampaign.objects.get()
        self.assertEqual(
            campaign.end_at - campaign.start_at,
            selected_duration,
        )

    def test_due_campaign_command_activates_and_finalizes_campaigns(self):
        now = timezone.now()
        scheduled_start = now - timedelta(minutes=1)
        scheduled_campaign = RankingRewardCampaign.objects.create(
            course=self.course,
            teacher=self.teacher,
            target_class_name='10-A',
            start_at=scheduled_start,
            end_at=scheduled_start + timedelta(days=7),
        )
        completed_end = now - timedelta(minutes=1)
        completed_campaign = RankingRewardCampaign.objects.create(
            course=self.course,
            teacher=self.teacher,
            target_class_name='10-A',
            start_at=completed_end - timedelta(days=7),
            end_at=completed_end,
            status='active',
        )

        call_command(
            'process_due_ranking_campaigns',
            stdout=io.StringIO(),
        )

        scheduled_campaign.refresh_from_db()
        completed_campaign.refresh_from_db()
        self.assertEqual(scheduled_campaign.status, 'active')
        self.assertEqual(completed_campaign.status, 'completed')
        self.assertEqual(completed_campaign.awards.count(), 5)


class TeacherRecognitionRewardWorkflowTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='recognition_teacher',
            password='password',
        )
        self.teacher.userprofile.role = 'teacher'
        self.teacher.userprofile.save()
        self.mentor = User.objects.create_user(
            username='recognition_mentor',
            password='password',
        )
        self.mentor.userprofile.role = 'mentor'
        self.mentor.userprofile.save()
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Rag‘bat kursi',
            description='',
            image='courses/reward.png',
        )
        self.student = self.create_enrolled_student(
            'recognition_student',
            '10-A',
        )
        self.other_student = self.create_enrolled_student(
            'recognition_other_student',
            '11-A',
        )
        MentorStudent.objects.create(
            mentor=self.mentor,
            student=self.student,
        )

    def create_enrolled_student(self, username, class_name):
        student = User.objects.create_user(
            username=username,
            password='password',
        )
        student.userprofile.role = 'student'
        student.userprofile.class_name = class_name
        student.userprofile.save()
        CourseEnrollment.objects.create(
            student=student,
            course=self.course,
            status='approved',
        )
        return student

    def test_teacher_class_selection_lists_only_that_class(self):
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse('teacher_rewards'),
            {'class_name': '10-A'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.student.username)
        self.assertNotContains(response, self.other_student.username)

    def test_teacher_cannot_submit_invalid_points_or_wrong_class_student(self):
        self.client.force_login(self.teacher)
        url = reverse('teacher_rewards')

        for student_id, points in (
            (self.student.id, '3'),
            (self.other_student.id, '1'),
        ):
            with self.subTest(student_id=student_id, points=points):
                response = self.client.post(
                    url,
                    {
                        'class_name': '10-A',
                        'student_id': student_id,
                        'reward_points': points,
                    },
                )
                self.assertEqual(response.status_code, 302)
                self.assertFalse(
                    TeacherRecognitionReward.objects.exists(),
                )

    def test_reward_requires_mentor_approval_before_student_receives_points(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse('teacher_rewards'),
            {
                'class_name': '10-A',
                'student_id': self.student.id,
                'reward_points': '2',
                'reason': 'Darsdagi faollik',
            },
        )

        self.assertEqual(response.status_code, 302)
        reward = TeacherRecognitionReward.objects.get()
        self.assertEqual(reward.reward_points, 2)
        self.assertEqual(reward.status, 'pending')

        self.client.force_login(self.mentor)
        response = self.client.get(reverse('mentor_reward_approvals'))
        self.assertContains(response, self.student.username)
        self.client.post(
            reverse('approve_teacher_reward', args=[reward.id]),
        )
        reward.refresh_from_db()
        self.assertEqual(reward.status, 'approved')
        self.assertEqual(reward.approved_by, self.mentor)

        self.client.force_login(self.teacher)
        teacher_response = self.client.get(
            reverse('teacher_rewards'),
            {'class_name': '10-A'},
        )
        self.assertContains(teacher_response, 'Ball qo‘yildi')
        self.assertContains(teacher_response, self.mentor.username)

        self.client.force_login(self.student)
        student_response = self.client.get(reverse('student_rewards'))
        self.assertContains(
            student_response,
            'Koordinator tasdiqladi — ball qo‘yildi',
        )
        self.assertEqual(student_response.context['approved_total'], 2)

    def test_mentor_cannot_approve_unassigned_student_reward(self):
        reward = TeacherRecognitionReward.objects.create(
            teacher=self.teacher,
            student=self.other_student,
            class_name='11-A',
            reward_points=1,
        )
        self.client.force_login(self.mentor)

        response = self.client.post(
            reverse('approve_teacher_reward', args=[reward.id]),
        )

        self.assertEqual(response.status_code, 404)
        reward.refresh_from_db()
        self.assertEqual(reward.status, 'pending')


class TeacherManualPenaltyWorkflowTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='penalty_teacher',
            password='password',
        )
        self.teacher.userprofile.role = 'teacher'
        self.teacher.userprofile.save()
        self.mentor = User.objects.create_user(
            username='penalty_mentor',
            password='password',
        )
        self.mentor.userprofile.role = 'mentor'
        self.mentor.userprofile.save()
        self.admin = User.objects.create_superuser(
            username='penalty_admin',
            email='penalty-admin@example.com',
            password='password',
        )
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Jarima kursi',
            description='',
            image='courses/penalty.png',
        )
        self.student = self.create_enrolled_student(
            'penalty_student',
            '10-A',
        )
        self.other_student = self.create_enrolled_student(
            'penalty_other_student',
            '11-A',
        )
        MentorStudent.objects.create(
            mentor=self.mentor,
            student=self.student,
        )

    def create_enrolled_student(self, username, class_name):
        student = User.objects.create_user(
            username=username,
            password='password',
        )
        student.userprofile.role = 'student'
        student.userprofile.class_name = class_name
        student.userprofile.save()
        CourseEnrollment.objects.create(
            student=student,
            course=self.course,
            status='approved',
        )
        return student

    def test_penalty_points_are_fixed_and_approval_is_visible_to_all_roles(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse('teacher_penalties'),
            {
                'class_name': '10-A',
                'student_id': self.student.id,
                'reason_code': 'without_uniform',
                'penalty_points': '99',
                'details': 'Forma olib kelinmagan',
            },
        )

        self.assertEqual(response.status_code, 302)
        penalty = TeacherManualPenalty.objects.get()
        self.assertEqual(penalty.penalty_points, 2)
        self.assertEqual(penalty.status, 'pending')

        self.client.force_login(self.mentor)
        mentor_response = self.client.get(
            reverse('mentor_penalty_approvals'),
        )
        self.assertContains(mentor_response, 'Formasiz kelish')
        self.client.post(
            reverse('approve_teacher_penalty', args=[penalty.id]),
        )
        penalty.refresh_from_db()
        self.assertEqual(penalty.status, 'approved')
        self.assertEqual(penalty.approved_by, self.mentor)

        teacher_response = self.client.get(
            reverse('teacher_penalties'),
            {'class_name': '10-A'},
        )
        self.assertContains(teacher_response, 'Mentor tasdiqladi')
        self.assertContains(teacher_response, self.mentor.username)

        self.client.force_login(self.student)
        student_response = self.client.get(reverse('student_penalties'))
        self.assertContains(
            student_response,
            'Mentor tasdiqladi — jarima hisobga olindi',
        )
        self.assertEqual(student_response.context['approved_total'], 2)

        self.client.force_login(self.admin)
        admin_response = self.client.get(reverse('admin_penalties'))
        self.assertContains(admin_response, self.student.username)
        self.assertContains(admin_response, 'Mentor tasdiqladi')

    def test_teacher_cannot_submit_unknown_reason_or_wrong_class_student(self):
        self.client.force_login(self.teacher)
        for student_id, reason_code in (
            (self.student.id, 'custom_reason'),
            (self.other_student.id, 'without_uniform'),
        ):
            with self.subTest(student_id=student_id, reason_code=reason_code):
                response = self.client.post(
                    reverse('teacher_penalties'),
                    {
                        'class_name': '10-A',
                        'student_id': student_id,
                        'reason_code': reason_code,
                    },
                )
                self.assertEqual(response.status_code, 302)
                self.assertFalse(TeacherManualPenalty.objects.exists())

    def test_mentor_cannot_confirm_penalty_for_unassigned_student(self):
        penalty = TeacherManualPenalty.objects.create(
            teacher=self.teacher,
            student=self.other_student,
            class_name='11-A',
            reason_code='without_uniform',
            penalty_points=2,
        )
        self.client.force_login(self.mentor)

        response = self.client.post(
            reverse('approve_teacher_penalty', args=[penalty.id]),
        )

        self.assertEqual(response.status_code, 404)
        penalty.refresh_from_db()
        self.assertEqual(penalty.status, 'pending')


class AssignmentDeadlinePenaltyTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='deadline_teacher',
            password='password',
        )
        self.student = User.objects.create_user(
            username='deadline_student',
            password='password',
        )
        self.profile = self.student.userprofile
        self.profile.class_name = '10-A'
        self.profile.save()
        self.course = Course.objects.create(
            teacher=self.teacher,
            title='Deadline kurs',
            description='',
            image='courses/deadline.png',
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title='Deadline dars',
            video_url='https://example.com/video',
            content='',
        )

    def test_missed_deadline_does_not_create_per_assignment_penalty(self):
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Muddatli vazifa',
            description='',
            score=5,
            target_class_name='10-A',
            available_at=timezone.now() - timedelta(days=2),
            deadline=timezone.now() - timedelta(days=1),
        )
        legacy_penalty = AssignmentDeadlinePenalty.objects.create(
            student=self.student,
            assignment=assignment,
            penalty_points=3,
        )

        penalty = recompute_assignment_deadline_penalty(
            self.student,
            assignment,
        )

        self.assertIsNone(penalty)
        legacy_penalty.refresh_from_db()
        self.assertFalse(legacy_penalty.is_active)
        self.assertEqual(legacy_penalty.penalty_points, 0)

    def test_dismissed_legacy_deadline_penalty_stays_hidden(self):
        deadline = timezone.now() - timedelta(hours=1)
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Tozalangan muddatli vazifa',
            description='',
            score=5,
            target_class_name='10-A',
            deadline=deadline,
        )
        penalty = AssignmentDeadlinePenalty.objects.create(
            student=self.student,
            assignment=assignment,
        )
        penalty = recompute_assignment_deadline_penalty(
            self.student,
            assignment,
        )
        self.assertIsNone(penalty)
        penalty = AssignmentDeadlinePenalty.objects.get(
            student=self.student,
            assignment=assignment,
        )
        penalty.is_active = False
        penalty.is_dismissed = True
        penalty.save()

        self.assertIsNone(
            recompute_assignment_deadline_penalty(
                self.student,
                assignment,
            )
        )
        penalty.refresh_from_db()
        self.assertFalse(penalty.is_active)
        self.assertTrue(penalty.is_dismissed)

        submission = AssignmentSubmission.objects.create(
            assignment=assignment,
            student=self.student,
            status='checked',
            score=5,
        )
        AssignmentSubmission.objects.filter(id=submission.id).update(
            created_at=deadline - timedelta(minutes=1),
        )
        self.assertIsNone(
            recompute_assignment_deadline_penalty(
                self.student,
                assignment,
            )
        )
        penalty.refresh_from_db()
        self.assertFalse(penalty.is_active)
        self.assertTrue(penalty.is_dismissed)

    def test_on_time_submission_removes_deadline_penalty(self):
        assignment = Assignment.objects.create(
            lesson=self.lesson,
            title='Muddatida topshirilgan vazifa',
            description='',
            score=5,
            target_class_name='10-A',
            deadline=timezone.now() - timedelta(hours=1),
        )
        submission = AssignmentSubmission.objects.create(
            assignment=assignment,
            student=self.student,
            status='checked',
            score=5,
        )
        AssignmentSubmission.objects.filter(
            id=submission.id,
        ).update(
            created_at=timezone.now() - timedelta(hours=2),
        )

        penalty = recompute_assignment_deadline_penalty(
            self.student,
            assignment,
        )

        self.assertIsNone(penalty)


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

    def approve_student_course(self, course):
        return CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status='approved',
        )

    def add_pdf_guide(self, lesson, filename='materials/guide.pdf'):
        return LessonMaterial.objects.create(
            lesson=lesson,
            title='Dars qo‘llanmasi',
            file=filename,
        )

    def complete_pdf_guide(self, lesson, material, page_count):
        for page_number in range(1, page_count + 1):
            response = self.client.post(
                reverse('record_lesson_guide_progress', args=[lesson.id]),
                {
                    'material_id': material.id,
                    'page_number': page_number,
                    'page_count': page_count,
                },
            )
            self.assertEqual(response.status_code, 200)

    def test_teacher_can_view_and_edit_owned_course_details(self):
        course = Course.objects.create(
            teacher=self.teacher,
            title='C++ dars',
            description='Boshlang‘ich kurs',
            image='courses/cpp.png',
            show_cpp_compiler=True,
        )
        self.teacher.userprofile.refresh_from_db()
        self.client.force_login(self.teacher)

        response = self.client.get(reverse('teacher_courses'))
        self.assertEqual(response.status_code, 200, response.get('Location'))
        self.assertContains(response, 'C++ dars')
        self.assertContains(response, reverse('teacher_course_edit', args=[course.id]))
        self.assertContains(response, reverse('course_detail', args=[course.id]))
        response = self.client.post(
            reverse('teacher_course_edit', args=[course.id]),
            {'title': 'C++ asoslari', 'description': 'Yangilangan tavsif', 'teacher': self.student.id},
        )
        self.assertRedirects(response, reverse('teacher_course_detail', args=[course.id]))
        course.refresh_from_db()
        self.assertEqual(course.title, 'C++ asoslari')
        self.assertEqual(course.description, 'Yangilangan tavsif')
        self.assertEqual(course.teacher, self.teacher)
        self.assertTrue(course.show_cpp_compiler)

    def test_teacher_cannot_edit_another_teachers_course(self):
        course = Course.objects.create(
            title='Boshqa kurs', description='Tavsif', teacher=self.admin,
        )
        self.teacher.userprofile.refresh_from_db()
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse('teacher_course_edit', args=[course.id]),
            {'title': 'O‘zgartirilgan', 'description': 'Tavsif'},
        )
        self.assertRedirects(response, '/')
        course.refresh_from_db()
        self.assertEqual(course.title, 'Boshqa kurs')

    def test_teacher_course_edit_rejects_empty_name(self):
        course = Course.objects.create(
            title='C++ dars', description='Tavsif', teacher=self.teacher,
        )
        self.teacher.userprofile.refresh_from_db()
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse('teacher_course_edit', args=[course.id]),
            {'title': '   ', 'description': 'Tavsif'},
        )
        self.assertEqual(response.status_code, 200, response.get('Location'))
        self.assertTrue(response.context['form'].has_error('title', 'required'))
        course.refresh_from_db()
        self.assertEqual(course.title, 'C++ dars')

    def test_admin_can_view_combined_lesson_penalty(self):
        course = Course.objects.create(
            teacher=self.teacher,
            title='Penalty course',
            description='Penalty course description',
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Penalty lesson',
            video_url='https://example.com/video',
            content='',
        )
        self.approve_student_course(course)
        Quiz.objects.create(
            lesson=lesson,
            title='Penalty quiz',
            passing_score=50,
            time_limit=30,
            is_active=True,
        )
        schedule = ClassSchedule.objects.create(
            teacher=self.teacher,
            course=course,
            weekday=1,
            period=1,
            subject='Matematika',
            class_name='10-A',
            lesson=lesson,
        )
        assignment = Assignment.objects.create(
            lesson=lesson,
            title='Late assignment',
            description='',
            schedule=schedule,
            deadline=timezone.now() - timedelta(days=1),
        )

        response = self.client.get(reverse('admin_penalties'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.student.username)
        self.assertContains(response, 'Akademik jarimalar')
        self.assertContains(response, assignment.title)
        self.assertContains(response, '-3 ball')

    def test_student_list_filters_by_profile_and_user_fields(self):
        profile = self.student.userprofile
        profile.class_name = '9-A'
        profile.club_memberships = 'Robototexnika, Shaxmat'
        profile.save()
        self.student.first_name = 'Dilnoza'
        self.student.email = 'dilnoza@example.com'
        self.student.save()

        response = self.client.get(
            reverse('students_list'),
            {
                'first_name': 'dil',
                'email': 'example',
                'class_name': '9-a',
                'club_memberships': 'shax',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['students']), [profile])
        self.assertContains(response, 'Robototexnika, Shaxmat')

    def test_results_and_student_list_show_top_five_per_class_and_for_it(self):
        for class_name, prefix, highest_score in (
            ('9-A', 'class-a', 95),
            ('IT 9-A', 'it', 100),
            ('10-B', 'it-club', 100),
        ):
            for index in range(6):
                user = User.objects.create_user(
                    username=f'{prefix}-{index + 1}',
                    first_name=f'Oquvchi {index + 1}',
                )
                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = 'student'
                profile.class_name = class_name
                profile.club_memberships = (
                    'IT' if prefix == 'it-club' else ''
                )
                profile.save()
                score = highest_score - index * 5
                Result.objects.create(
                    user=user,
                    score=score,
                    percentage=score,
                )

        results_response = self.client.get(reverse('results_list'))
        self.assertEqual(results_response.status_code, 200)
        self.assertContains(results_response, 'Sinflar bo‘yicha TOP-5')
        class_rankings = results_response.context['class_top_students']
        self.assertContains(results_response, 'TOP Talabalar')
        self.assertContains(results_response, 'IT sinfidagi TOP-5 o‘quvchilar')
        self.assertContains(results_response, 'Yutuq belgisi')
        self.assertContains(results_response, 'rounded-circle')
        self.assertEqual(
            len(results_response.context['top_test_students']),
            5,
        )
        class_a_ranking = next(
            group for group in class_rankings
            if group['class_name'] == '9-A'
        )
        self.assertEqual(len(class_a_ranking['students']), 5)
        self.assertEqual(
            class_a_ranking['students'][0]['user'].username,
            'class-a-1',
        )

        it_top_students = results_response.context['it_top_students']
        self.assertEqual(len(it_top_students), 5)
        self.assertEqual(
            it_top_students[0]['user'].username,
            'it-1',
        )
        self.assertNotIn(
            'it-6',
            [student['user'].username for student in it_top_students],
        )
        self.assertContains(
            results_response,
            'IT to‘garagidagi TOP-5 o‘quvchilar',
        )
        it_club_top_students = results_response.context[
            'it_club_top_students'
        ]
        self.assertEqual(len(it_club_top_students), 5)
        self.assertEqual(
            it_club_top_students[0]['user'].username,
            'it-club-1',
        )
        self.assertNotIn(
            'it-club-6',
            [student['user'].username for student in it_club_top_students],
        )
        self.assertNotIn(
            'it-1',
            [student['user'].username for student in it_club_top_students],
        )

        students_response = self.client.get(reverse('students_list'))
        self.assertNotContains(students_response, 'IT sinfidagi TOP-5')
        self.assertNotContains(
            students_response,
            'IT to‘garagidagi TOP-5',
        )

    @override_settings(
        AI_PROVIDER='auto',
        GROQ_API_KEY='',
        OPENROUTER_API_KEY='gsk_test-key',
        GROQ_MODEL='meta-llama/llama-4-scout-17b-16e-instruct',
    )
    def test_ai_provider_detects_groq_key_in_legacy_setting(self):
        config = get_ai_provider_config()

        self.assertEqual(config.provider, 'groq')
        self.assertEqual(config.api_key, 'gsk_test-key')
        self.assertEqual(
            config.url,
            'https://api.groq.com/openai/v1/chat/completions',
        )
        self.assertEqual(
            config.model,
            'openai/gpt-oss-120b',
        )
        self.assertEqual(config.max_tokens_parameter, 'max_completion_tokens')
        self.assertNotIn('HTTP-Referer', config.headers)

    @override_settings(
        AI_PROVIDER='auto',
        GROQ_API_KEY='',
        OPENROUTER_API_KEY='gsk_test-key',
        GROQ_MODEL='openai/gpt-oss-120b',
    )
    @patch('main.views.chatbot_views.requests.post')
    def test_chatbot_sends_groq_key_to_groq_endpoint(self, post):
        self.client.force_login(self.student)
        api_response = Mock()
        api_response.json.return_value = {
            'choices': [{'message': {'content': 'Groq javobi'}}],
        }
        post.return_value = api_response

        response = self.client.post(
            reverse('chatbot'),
            {'question': 'Salom'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Groq javobi')
        self.assertEqual(
            post.call_args.args[0],
            'https://api.groq.com/openai/v1/chat/completions',
        )
        self.assertEqual(
            post.call_args.kwargs['headers']['Authorization'],
            'Bearer gsk_test-key',
        )
        self.assertEqual(
            post.call_args.kwargs['json']['model'],
            'openai/gpt-oss-120b',
        )
        self.assertEqual(
            post.call_args.kwargs['json']['max_completion_tokens'],
            1200,
        )

    def test_mentor_student_assignment_lists_class_filter_options(self):
        self.student.userprofile.class_name = '10-A'
        self.student.userprofile.save()

        other_student = User.objects.create_user(username='other-student')
        other_profile, _ = UserProfile.objects.get_or_create(user=other_student)
        other_profile.role = 'student'
        other_profile.class_name = '9-B'
        other_profile.save()

        response = self.client.get(reverse('mentor_students'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['student_classes'], ['10-A', '9-B'])
        self.assertContains(response, 'id="student-class-filter"')
        self.assertContains(response, 'data-student-class="10-A"')
        self.assertContains(response, 'data-student-class="9-B"')

    def test_teacher_students_can_filter_by_class_and_course(self):
        self.client.force_login(self.teacher)
        self.student.userprofile.class_name = '10-A'
        self.student.userprofile.save()
        course = Course.objects.create(
            title='Python asoslari',
            description='',
            image='courses/python-asoslari.jpg',
            teacher=self.teacher,
        )
        another_course = Course.objects.create(
            title='Java asoslari',
            description='',
            image='courses/java-asoslari.jpg',
            teacher=self.teacher,
        )
        CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status='approved',
        )
        CourseEnrollment.objects.create(
            student=self.student,
            course=another_course,
            status='approved',
        )
        other_student = User.objects.create_user(username='other-student')
        other_student.userprofile.class_name = '9-B'
        other_student.userprofile.save()
        CourseEnrollment.objects.create(
            student=other_student,
            course=course,
            status='approved',
        )

        response = self.client.get(
            reverse('teacher_students'),
            {'class_name': '10-A', 'course_id': str(course.id)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context['enrollments']),
            [
                CourseEnrollment.objects.get(
                    student=self.student,
                    course=course,
                    status='approved',
                )
            ],
        )
        self.assertContains(response, 'Sinf')
        self.assertContains(response, 'Python asoslari')

    def test_teacher_can_transfer_student_to_another_owned_course(self):
        self.client.force_login(self.teacher)
        source_course = Course.objects.create(
            title='Boshlang‘ich kurs',
            description='',
            image='courses/source.jpg',
            teacher=self.teacher,
        )
        target_course = Course.objects.create(
            title='Yangi kurs',
            description='',
            image='courses/target.jpg',
            teacher=self.teacher,
        )
        enrollment = CourseEnrollment.objects.create(
            student=self.student,
            course=source_course,
            status='approved',
        )

        response = self.client.post(
            reverse(
                'teacher_transfer_student',
                args=[enrollment.id],
            ),
            {'target_course_id': target_course.id},
        )

        self.assertRedirects(response, reverse('teacher_students'))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.course_id, target_course.id)
        self.assertEqual(enrollment.status, 'approved')

    def test_teacher_cannot_transfer_student_to_another_teachers_course(self):
        self.client.force_login(self.teacher)
        source_course = Course.objects.create(
            title='O‘qituvchi kursi',
            description='',
            image='courses/source.jpg',
            teacher=self.teacher,
        )
        other_teacher = User.objects.create_user(username='other-teacher')
        other_teacher.userprofile.role = 'teacher'
        other_teacher.userprofile.save()
        other_course = Course.objects.create(
            title='Boshqa o‘qituvchi kursi',
            description='',
            image='courses/other.jpg',
            teacher=other_teacher,
        )
        enrollment = CourseEnrollment.objects.create(
            student=self.student,
            course=source_course,
            status='approved',
        )

        response = self.client.post(
            reverse(
                'teacher_transfer_student',
                args=[enrollment.id],
            ),
            {'target_course_id': other_course.id},
        )

        self.assertEqual(response.status_code, 404)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.course_id, source_course.id)

    def test_teacher_can_remove_student_from_one_course_only(self):
        self.client.force_login(self.teacher)
        course = Course.objects.create(
            title='Kursdan olib tashlash',
            description='',
            image='courses/remove.jpg',
            teacher=self.teacher,
        )
        other_course = Course.objects.create(
            title='Qoladigan kurs',
            description='',
            image='courses/keep.jpg',
            teacher=self.teacher,
        )
        enrollment = CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status='approved',
        )
        other_enrollment = CourseEnrollment.objects.create(
            student=self.student,
            course=other_course,
            status='approved',
        )

        response = self.client.post(
            reverse(
                'teacher_remove_student_from_course',
                args=[enrollment.id],
            ),
        )

        self.assertRedirects(response, reverse('teacher_students'))
        self.assertFalse(
            CourseEnrollment.objects.filter(id=enrollment.id).exists()
        )
        self.assertTrue(
            CourseEnrollment.objects.filter(id=other_enrollment.id).exists()
        )

    def test_homepage_start_actions_open_login(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        login_url = reverse('login')
        self.assertContains(response, f'href="{login_url}"')
        self.assertNotContains(response, 'href="/register/"')
        self.assertContains(response, 'Tizimga kirish')

    def test_login_page_only_shows_login_fields(self):
        self.client.logout()
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertNotContains(response, 'name="email"')
        self.assertNotContains(response, 'Adminga murojaat qiling.')
        self.assertNotContains(response, 'Ro‘yxatdan o‘tish')

    def test_student_profile_displays_class_and_edit_action(self):
        profile = self.student.userprofile
        profile.class_name = '10-B'
        profile.save()

        list_response = self.client.get(reverse('students_list'))
        self.assertContains(
            list_response,
            f'href="{reverse("admin_student_profile", args=[profile.id])}"',
        )

        response = self.client.get(
            reverse('admin_student_profile', args=[profile.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '10-B')
        self.assertContains(
            response,
            f'href="{reverse("student_edit", args=[profile.id])}"',
        )

        edit_response = self.client.get(
            reverse('student_edit', args=[profile.id])
        )
        self.assertContains(edit_response, 'enctype="multipart/form-data"')
        self.assertContains(edit_response, 'name="profile_image"')
        self.assertContains(edit_response, 'name="club_memberships"')

    def test_student_edit_updates_class(self):
        profile = self.student.userprofile
        response = self.client.post(
            reverse('student_edit', args=[profile.id]),
            {
                'username': self.student.username,
                'first_name': self.student.first_name,
                'last_name': self.student.last_name,
                'email': self.student.email,
                'class_name': '8-C',
                'club_memberships': 'Robototexnika, Shaxmat',
            },
        )

        self.assertRedirects(response, reverse('students_list'))
        profile.refresh_from_db()
        self.assertEqual(profile.class_name, '8-C')
        self.assertEqual(
            profile.club_memberships,
            'Robototexnika, Shaxmat',
        )

    def test_student_password_can_be_reset_with_validated_new_password(self):
        reset_url = reverse(
            'student_password_reset',
            args=[self.student.userprofile.id],
        )
        response = self.client.post(
            reset_url,
            {
                'new_password1': 'A-Strong-Student-Access-9482!',
                'new_password2': 'A-Strong-Student-Access-9482!',
            },
        )

        self.assertRedirects(response, reverse('students_list'))
        self.student.refresh_from_db()
        self.assertTrue(
            self.student.check_password('A-Strong-Student-Access-9482!')
        )

    def test_student_password_reset_rejects_mismatched_values(self):
        response = self.client.post(
            reverse(
                'student_password_reset',
                args=[self.student.userprofile.id],
            ),
            {
                'new_password1': 'A-Strong-Student-Access-9482!',
                'new_password2': 'Different-Value-9482!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertFalse(self.student.has_usable_password())

    def test_student_add_uses_admin_layout_and_clear_form_labels(self):
        response = self.client.get(reverse('student_add'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'StanfordEduAI Admin')
        self.assertContains(response, 'Yangi talaba qo‘shish')
        self.assertContains(response, 'name="profile_image"')

    def test_pending_student_cannot_open_course_lesson(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Pending course',
            description='',
            image='courses/pending-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Locked lesson',
            video_url='https://example.com/video',
            content='Locked content',
        )
        CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status='pending',
        )
        lesson_url = reverse('lesson_detail', args=[lesson.id])

        course_response = self.client.get(
            reverse('course_detail', args=[course.id])
        )
        self.assertEqual(course_response.status_code, 200)
        self.assertNotContains(course_response, f'href="{lesson_url}"')
        self.assertContains(course_response, 'Admin tasdiqlagandan keyin ochiladi')

        lesson_response = self.client.get(lesson_url)
        self.assertRedirects(
            lesson_response,
            reverse('course_detail', args=[course.id]),
        )
        video_response = self.client.post(
            reverse('record_lesson_guide_progress', args=[lesson.id])
        )
        self.assertEqual(video_response.status_code, 403)

    def test_approved_student_can_open_course_lesson(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Approved course',
            description='',
            image='courses/approved-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Unlocked lesson',
            video_url='https://example.com/video',
            content='Lesson content',
        )
        self.approve_student_course(course)
        lesson_url = reverse('lesson_detail', args=[lesson.id])

        course_response = self.client.get(
            reverse('course_detail', args=[course.id])
        )
        self.assertContains(course_response, f'href="{lesson_url}"')
        self.assertEqual(self.client.get(lesson_url).status_code, 200)

    def test_next_lesson_requires_quiz_and_half_of_assignments(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Sequential course',
            description='',
            image='courses/sequential-course.jpg',
            teacher=self.teacher,
        )
        first_lesson = Lesson.objects.create(
            course=course,
            title='First lesson',
            video_url='https://example.com/first',
            content='First lesson content',
            order=1,
        )
        next_lesson = Lesson.objects.create(
            course=course,
            title='Next lesson',
            video_url='https://example.com/next',
            content='Next lesson content',
            order=2,
        )
        quiz = Quiz.objects.create(
            title='First lesson quiz',
            lesson=first_lesson,
        )
        next_quiz = Quiz.objects.create(
            title='Next lesson quiz',
            lesson=next_lesson,
        )
        next_assignment = Assignment.objects.create(
            lesson=next_lesson,
            title='Next lesson assignment',
            description='Solve the problem.',
        )
        assignments = [
            Assignment.objects.create(
                lesson=first_lesson,
                title=f'Assignment {index}',
                description='Solve the problem.',
                assignment_type='code',
            )
            for index in range(2)
        ]
        self.approve_student_course(course)
        course_url = reverse('course_detail', args=[course.id])
        next_lesson_url = reverse('lesson_detail', args=[next_lesson.id])
        self.assertRedirects(self.client.get(next_lesson_url), course_url)
        self.assertRedirects(
            self.client.get(
                reverse('quiz:quiz_start', args=[next_quiz.id])
            ),
            course_url,
        )
        self.assertRedirects(
            self.client.post(
                reverse(
                    'add_assignment_submission',
                    args=[next_assignment.id],
                ),
                {'message': 'My answer'},
            ),
            course_url,
        )
        self.assertEqual(
            self.client.post(
                reverse(
                    'record_lesson_guide_progress',
                    args=[next_lesson.id],
                )
            ).status_code,
            403,
        )

        course_response = self.client.get(course_url)
        self.assertContains(
            course_response,
            reverse('lesson_detail', args=[first_lesson.id]),
        )
        self.assertNotContains(course_response, f'href="{next_lesson_url}"')

        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            percentage=59,
            is_passed=True,
        )
        self.assertRedirects(self.client.get(next_lesson_url), course_url)
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            percentage=60,
            is_passed=True,
        )
        self.assertRedirects(self.client.get(next_lesson_url), course_url)

        AssignmentSubmission.objects.create(
            assignment=assignments[0],
            student=self.student,
        )
        self.assertEqual(self.client.get(next_lesson_url).status_code, 200)

    def test_lesson_without_quiz_requires_half_of_assignments(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Assignments-only course',
            description='',
            image='courses/assignments-only-course.jpg',
            teacher=self.teacher,
        )
        first_lesson = Lesson.objects.create(
            course=course,
            title='First lesson',
            video_url='https://example.com/first',
            content='First lesson content',
            order=1,
        )
        next_lesson = Lesson.objects.create(
            course=course,
            title='Next lesson',
            video_url='https://example.com/next',
            content='Next lesson content',
            order=2,
        )
        assignments = [
            Assignment.objects.create(
                lesson=first_lesson,
                title=f'Assignment {index}',
                description='Solve the problem.',
            )
            for index in range(2)
        ]
        self.approve_student_course(course)
        next_lesson_url = reverse('lesson_detail', args=[next_lesson.id])

        self.assertRedirects(
            self.client.get(next_lesson_url),
            reverse('course_detail', args=[course.id]),
        )
        AssignmentSubmission.objects.create(
            assignment=assignments[0],
            student=self.student,
        )
        self.assertEqual(self.client.get(next_lesson_url).status_code, 200)

    def test_students_export_returns_filtered_xlsx(self):
        profile = self.student.userprofile
        profile.class_name = '7-A'
        profile.save()
        self.student.first_name = 'Ali'
        self.student.save()

        response = self.client.get(
            reverse('students_export'),
            {'class_name': '7-A'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        with zipfile.ZipFile(io.BytesIO(response.content)) as workbook:
            worksheet = workbook.read('xl/worksheets/sheet1.xml')
        self.assertIn(b'7-A', worksheet)
        self.assertIn(b'Ali', worksheet)
        self.assertIn('To‘garak a’zolari'.encode(), worksheet)

    def test_student_import_creates_accounts_from_xlsx(self):
        workbook = io.BytesIO()
        with zipfile.ZipFile(workbook, 'w') as archive:
            archive.writestr(
                'xl/workbook.xml',
                '<workbook xmlns="http://schemas.openxmlformats.org/'
                'spreadsheetml/2006/main" xmlns:r="http://schemas.openxml'
                'formats.org/officeDocument/2006/relationships">'
                '<sheets><sheet name="Talabalar" sheetId="1" r:id="rId1"/>'
                '</sheets></workbook>',
            )
            archive.writestr(
                'xl/_rels/workbook.xml.rels',
                '<Relationships xmlns="http://schemas.openxmlformats.org/'
                'package/2006/relationships"><Relationship Id="rId1" '
                'Target="worksheets/sheet1.xml" '
                'Type="http://schemas.openxmlformats.org/officeDocument/'
                '2006/relationships/worksheet"/></Relationships>',
            )
            archive.writestr(
                'xl/worksheets/sheet1.xml',
                '<worksheet xmlns="http://schemas.openxmlformats.org/'
                'spreadsheetml/2006/main"><sheetData>'
                '<row r="1">'
                '<c r="A1" t="inlineStr"><is><t>Username</t></is></c>'
                '<c r="B1" t="inlineStr"><is><t>Ism</t></is></c>'
                '<c r="C1" t="inlineStr"><is><t>Familiya</t></is></c>'
                '<c r="D1" t="inlineStr"><is><t>Email</t></is></c>'
                '<c r="E1" t="inlineStr"><is><t>Sinf</t></is></c>'
                '<c r="F1" t="inlineStr"><is><t>To‘garak a’zolari</t></is></c>'
                '</row><row r="2">'
                '<c r="A2" t="inlineStr"><is><t>imported-student</t></is></c>'
                '<c r="B2" t="inlineStr"><is><t>Ali</t></is></c>'
                '<c r="C2" t="inlineStr"><is><t>Valiyev</t></is></c>'
                '<c r="D2" t="inlineStr"><is><t>ali@example.com</t></is></c>'
                '<c r="E2" t="inlineStr"><is><t>7-A</t></is></c>'
                '<c r="F2" t="inlineStr"><is><t>Robototexnika</t></is></c>'
                '</row></sheetData></worksheet>',
            )
        workbook.seek(0)
        upload = SimpleUploadedFile(
            'students.xlsx',
            workbook.read(),
            content_type='application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet',
        )

        response = self.client.post(
            reverse('student_import'),
            {'excel_file': upload},
        )

        self.assertRedirects(response, reverse('students_list'))
        imported = User.objects.get(username='imported-student')
        self.assertEqual(imported.userprofile.class_name, '7-A')
        self.assertEqual(
            imported.userprofile.club_memberships,
            'Robototexnika',
        )
        self.assertEqual(imported.userprofile.role, 'student')
        self.assertFalse(imported.has_usable_password())

    def test_dashboard_counts_only_students(self):
        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['students_count'], 1)

    def test_login_redirects_to_role_dashboard(self):
        users_and_dashboards = (
            (self.admin, 'admin_dashboard'),
            (self.teacher, 'teacher_dashboard'),
            (self.mentor, 'mentor_dashboard'),
            (self.student, 'student_dashboard'),
        )

        for user, dashboard_name in users_and_dashboards:
            with self.subTest(role=user.userprofile.role):
                user.set_password('test-password')
                user.save()
                self.client.logout()

                response = self.client.post(
                    reverse('login'),
                    {
                        'username': user.username,
                        'password': 'test-password',
                    },
                )

                self.assertRedirects(
                    response,
                    reverse(dashboard_name),
                    fetch_redirect_response=False,
                )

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
                if user.userprofile.role == 'student':
                    self.assertContains(
                        response,
                        'Profil ma’lumotlarini tahrirlash',
                    )
                    self.assertNotContains(
                        response,
                        "Profil rasmini o'zgartirish",
                    )
                else:
                    self.assertContains(
                        response,
                        "Profil rasmini o'zgartirish",
                    )

    def test_profile_edit_only_allows_non_students_to_upload_image(self):
        for user in (self.admin, self.teacher, self.mentor, self.student):
            with self.subTest(role=user.userprofile.role):
                self.client.force_login(user)
                response = self.client.get(reverse('user_profile_edit'))

                self.assertEqual(response.status_code, 200)
                if user.userprofile.role == 'student':
                    self.assertNotContains(response, 'name="profile_image"')
                    self.assertNotContains(response, 'Profil rasmi')
                else:
                    self.assertContains(response, 'name="profile_image"')
                    self.assertContains(response, 'accept="image/*"')

    def test_role_panels_have_telegram_connect_link(self):
        dashboard_urls = (
            ('admin_dashboard', self.admin),
            ('teacher_dashboard', self.teacher),
            ('mentor_dashboard', self.mentor),
            ('student_dashboard', self.student),
        )

        for dashboard_name, user in dashboard_urls:
            with self.subTest(role=user.userprofile.role):
                self.client.force_login(user)
                response = self.client.get(reverse(dashboard_name))

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response,
                    f'href="{reverse("generate_telegram_token")}"',
                )

    def test_student_cannot_upload_profile_image_directly(self):
        self.client.force_login(self.student)
        image = SimpleUploadedFile(
            'student-photo.jpg',
            b'not-an-image',
            content_type='image/jpeg',
        )
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse('user_profile_edit'),
                    {
                        'first_name': 'Student',
                        'last_name': 'User',
                        'email': 'student@example.com',
                        'profile_image': image,
                    },
                )

        self.assertRedirects(response, reverse('user_profile_edit'))
        self.student.userprofile.refresh_from_db()
        self.assertFalse(self.student.userprofile.profile_image)

    def test_general_dashboard_url_is_removed(self):
        self.client.force_login(self.student)
        response = self.client.get('/dashboard/')

        self.assertEqual(response.status_code, 404)

    def test_student_dashboard_shows_top_students_by_course(self):
        self.student.userprofile.class_name = '9-A'
        self.student.userprofile.save(update_fields=['class_name'])

        course = Course.objects.create(
            title='Python',
            description='Python kursi',
        )
        lesson = Lesson.objects.create(
            course=course,
            title='1-dars',
            video_url='',
            content='Dars',
        )
        quiz = Quiz.objects.create(
            title='Python testi',
            lesson=lesson,
        )
        CourseEnrollment.objects.create(
            student=self.student,
            course=course,
            status='approved',
        )
        QuizAttempt.objects.create(
            user=self.student,
            quiz=quiz,
            status='submitted',
            percentage=96,
        )

        self.client.force_login(self.student)
        response = self.client.get(reverse('student_dashboard'))

        self.assertEqual(response.status_code, 200)
        rankings = response.context['course_rankings']
        self.assertEqual(len(rankings), 1)
        self.assertEqual(rankings[0]['course'], course)
        self.assertEqual(rankings[0]['class_name'], '9-A')
        self.assertContains(response, 'TOP Talabalar')
        self.assertContains(response, 'Python')
        self.assertContains(response, 'Sinf: <strong>9-A</strong>')
        self.assertContains(response, '96,0%')

    def test_student_dashboard_limits_course_ranking_to_top_five_classmates(self):
        self.student.userprofile.class_name = '9-A'
        self.student.userprofile.save(update_fields=['class_name'])

        course = Course.objects.create(
            title='Python',
            description='Python kursi',
        )
        lesson = Lesson.objects.create(
            course=course,
            title='1-dars',
            video_url='',
            content='Dars',
        )
        quiz = Quiz.objects.create(
            title='Python testi',
            lesson=lesson,
        )

        classmates = [(self.student, 96)]
        for index, score in enumerate((80, 81, 82, 83, 84, 85), start=1):
            classmate = User.objects.create_user(
                username=f'classmate-{index}',
            )
            profile, _ = UserProfile.objects.get_or_create(user=classmate)
            profile.role = 'student'
            profile.class_name = '9-A'
            profile.save()
            classmates.append((classmate, score))

        other_class_student = User.objects.create_user(
            username='other-class-student',
        )
        other_class_profile, _ = UserProfile.objects.get_or_create(
            user=other_class_student,
        )
        other_class_profile.role = 'student'
        other_class_profile.class_name = '9-B'
        other_class_profile.save()
        classmates.append((other_class_student, 100))

        for classmate, score in classmates:
            CourseEnrollment.objects.create(
                student=classmate,
                course=course,
                status='approved',
            )
            QuizAttempt.objects.create(
                user=classmate,
                quiz=quiz,
                status='submitted',
                percentage=score,
            )

        self.client.force_login(self.student)
        response = self.client.get(reverse('student_dashboard'))

        self.assertEqual(response.status_code, 200)
        ranked_students = response.context['course_rankings'][0]['students']
        self.assertEqual(len(ranked_students), 5)
        self.assertEqual(
            [row['user'].username for row in ranked_students],
            [
                'student',
                'classmate-6',
                'classmate-5',
                'classmate-4',
                'classmate-3',
            ],
        )
        self.assertNotContains(response, 'other-class-student')

    def test_notifications_redirect_to_role_question_pages(self):
        users_and_targets = (
            (self.admin, 'questions_list'),
            (self.teacher, 'teacher_questions'),
            (self.mentor, 'mentor_questions'),
        )

        for user, target_name in users_and_targets:
            with self.subTest(role=user.userprofile.role):
                self.client.force_login(user)
                response = self.client.get(reverse('notifications'))
                self.assertRedirects(
                    response,
                    reverse(target_name),
                    fetch_redirect_response=False,
                )

    def test_admin_users_list_shows_profile_images(self):
        profile = self.student.userprofile
        profile.profile_image.name = 'profiles/student-avatar.jpg'
        profile.save(update_fields=['profile_image'])

        self.client.force_login(self.admin)
        response = self.client.get(reverse('users_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'src="{profile.profile_image.url}"')

    def test_admin_users_list_filters_by_search_role_and_class(self):
        profile = self.student.userprofile
        profile.class_name = '9-A'
        profile.save()
        self.student.first_name = 'Dilnoza'
        self.student.save()

        other_user = User.objects.create_user(
            username='another-student',
            first_name='Dilshod',
        )
        other_profile, _ = UserProfile.objects.get_or_create(user=other_user)
        other_profile.role = 'student'
        other_profile.class_name = '9-B'
        other_profile.save()

        response = self.client.get(
            reverse('users_list'),
            {'search': 'dil', 'role': 'student', 'class_name': '9-A'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['profiles']), [profile])

    def test_online_compiler_pages_use_local_editors(self):
        for language in ('cpp', 'java', 'python'):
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
                if language == 'cpp':
                    self.assertContains(response, 'using namespace std;')
                    self.assertContains(response, 'cout &lt;&lt;')
                    self.assertNotContains(response, 'std::cout')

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

    @override_settings(
        JUDGE0_API_URL='https://judge0.example',
        JUDGE0_API_KEY='',
    )
    @patch('main.views.lesson_views.requests.post')
    def test_python_compiler_run_uses_judge0_api(self, post):
        api_response = Mock()
        api_response.json.return_value = {
            'stdout': 'Salom, dunyo!',
            'status': {'description': 'Accepted'},
        }
        post.return_value = api_response

        response = self.client.post(
            reverse('online_compiler_run', args=['python']),
            data=json.dumps({
                'source_code': 'print("Salom, dunyo!")',
                'stdin': '',
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['stdout'], 'Salom, dunyo!')
        self.assertEqual(
            post.call_args.kwargs['json']['language_id'],
            92,
        )

    @override_settings(
        JUDGE0_API_URL='https://judge0.example',
        JUDGE0_API_KEY='',
    )
    @patch(
        'main.views.lesson_views.requests.post',
        side_effect=requests.ConnectionError,
    )
    def test_compiler_run_explains_connection_errors(self, post):
        response = self.client.post(
            reverse('online_compiler_run', args=['cpp']),
            data=json.dumps({
                'source_code': 'int main() { return 0; }',
                'stdin': '',
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn('JUDGE0_API_URL', response.json()['error'])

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

    def test_code_assignment_embeds_cpp_compiler_in_submission_form(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='C++ course',
            description='',
            image='courses/cpp-course.jpg',
            teacher=self.teacher,
            show_cpp_compiler=True,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='C++ lesson',
            video_url='',
            content='',
        )
        Assignment.objects.create(
            lesson=lesson,
            title='C++ task',
            description='',
            assignment_type='code',
        )
        self.approve_student_course(course)

        response = self.client.get(
            reverse('lesson_detail', args=[lesson.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="inline-code-compiler"')
        self.assertContains(response, 'data-language="cpp"')
        self.assertContains(
            response,
            reverse('online_compiler_run', args=['cpp']),
        )
        self.assertContains(response, 'name="message"')
        self.assertNotContains(response, '⚙️ C++ Compiler')

    def test_python_compiler_is_rendered_for_each_assignment_type(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Python course',
            description='',
            image='courses/python-course.jpg',
            teacher=self.teacher,
            show_compiler=True,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Python lesson',
            video_url='',
            content='',
        )
        Assignment.objects.create(
            lesson=lesson,
            title='Python text task',
            description='',
            assignment_type='text',
        )
        Assignment.objects.create(
            lesson=lesson,
            title='Python code task',
            description='',
            assignment_type='code',
        )
        self.approve_student_course(course)

        response = self.client.get(
            reverse('lesson_detail', args=[lesson.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'class="inline-code-compiler"',
            count=2,
        )
        self.assertContains(
            response,
            'data-language="python"',
            count=2,
        )
        self.assertContains(
            response,
            reverse('online_compiler_run', args=['python']),
        )
        self.assertContains(response, 'placeholder="Javobingizni shu yerga yozing..."')
        self.assertContains(
            response,
            'class="code-assignment-input inline-code-submission-source"',
        )
        self.assertNotContains(response, '🐍 Python Compiler')

    def test_teacher_submission_page_shows_task_and_course_compiler_code(self):
        self.client.force_login(self.admin)
        code = 'print(1)'
        description = '<p>To‘liq <strong>vazifa sharti</strong></p>'

        for language, compiler_field in (
            ('python', 'show_compiler'),
            ('cpp', 'show_cpp_compiler'),
            ('java', 'show_java_compiler'),
        ):
            with self.subTest(language=language):
                course = Course.objects.create(
                    title=f'{language} course',
                    description='',
                    image='courses/programming.jpg',
                    teacher=self.teacher,
                    **{compiler_field: True},
                )
                lesson = Lesson.objects.create(
                    course=course,
                    title=f'{language} lesson',
                    video_url='',
                    content='',
                )
                assignment = Assignment.objects.create(
                    lesson=lesson,
                    title=f'{language} task',
                    description=description,
                    assignment_type='code',
                )
                submission = AssignmentSubmission.objects.create(
                    assignment=assignment,
                    student=self.student,
                    message=code,
                )

                response = self.client.get(
                    reverse('teacher_check_submission', args=[submission.id])
                )

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response,
                    'To‘liq <strong>vazifa sharti</strong>',
                )
                self.assertContains(response, f'data-language="{language}"')
                self.assertContains(
                    response,
                    reverse('online_compiler_run', args=[language]),
                )
                self.assertContains(response, code)
                self.assertContains(response, 'data-readonly="true"')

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

    def test_pdf_guide_replaces_video_in_lesson(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Guide course',
            description='',
            image='courses/guide-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Guide lesson',
            lesson_type='pdf',
            video_url='https://youtu.be/dQw4w9WgXcQ',
            content='',
        )
        self.approve_student_course(course)
        self.add_pdf_guide(lesson)

        response = self.client.get(
            reverse('lesson_detail', args=[lesson.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['enforce_guide_read'])
        self.assertContains(response, 'data-guide-reader')
        self.assertContains(response, 'data-guide-gated disabled')
        self.assertContains(response, 'pdf.js/3.11.174/pdf.min.js')
        self.assertNotContains(response, 'lesson-video')

    def test_guide_progress_must_be_sequential_and_unlocks_lesson(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Guide course',
            description='',
            image='courses/guide-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Guide lesson',
            content='',
        )
        self.approve_student_course(course)
        material = self.add_pdf_guide(lesson)
        additional_material = self.add_pdf_guide(
            lesson,
            filename='materials/additional-guide.pdf',
        )
        progress_url = reverse(
            'record_lesson_guide_progress',
            args=[lesson.id],
        )

        response = self.client.get(
            reverse('lesson_detail', args=[lesson.id])
        )
        self.assertFalse(response.context['guide_completed'])
        self.assertTrue(response.context['enforce_guide_read'])

        response = self.client.post(
            progress_url,
            {
                'material_id': material.id,
                'page_number': 2,
                'page_count': 2,
            },
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            progress_url,
            {
                'material_id': material.id,
                'page_number': 1,
                'page_count': 2,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['completed'])

        response = self.client.post(
            progress_url,
            {
                'material_id': material.id,
                'page_number': 2,
                'page_count': 2,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['completed'])
        self.assertFalse(response.json()['all_guides_completed'])
        self.assertTrue(
            LessonMaterialProgress.objects.get(
                user=self.student,
                material=material,
            ).completed_at
        )

        self.complete_pdf_guide(lesson, additional_material, 2)
        self.assertTrue(
            LessonMaterialProgress.objects.get(
                user=self.student,
                material=additional_material,
            ).completed_at
        )
        response = self.client.get(
            reverse('lesson_detail', args=[lesson.id])
        )
        self.assertTrue(response.context['guide_completed'])
        self.assertFalse(response.context['enforce_guide_read'])
        self.assertNotContains(response, 'data-guide-gated disabled')

    def test_quiz_cannot_start_before_reading_pdf_guide(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Guide course',
            description='',
            image='courses/guide-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Guide lesson',
            video_url='',
            content='',
        )
        guide = self.add_pdf_guide(lesson)
        self.approve_student_course(course)
        quiz = Quiz.objects.create(
            lesson=lesson,
            title='Lesson quiz',
        )

        response = self.client.get(
            reverse('quiz:quiz_start', args=[quiz.id])
        )

        self.assertRedirects(
            response,
            reverse('lesson_detail', args=[lesson.id]),
        )
        self.assertFalse(
            QuizAttempt.objects.filter(
                user=self.student,
                quiz=quiz,
            ).exists()
        )

        self.complete_pdf_guide(lesson, guide, 1)
        response = self.client.get(
            reverse('quiz:quiz_start', args=[quiz.id])
        )
        attempt = QuizAttempt.objects.get(
            user=self.student,
            quiz=quiz,
        )
        self.assertRedirects(
            response,
            reverse('quiz:quiz_play', args=[attempt.id]),
        )

    def test_assignment_cannot_be_submitted_before_reading_pdf_guide(self):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title='Guide course',
            description='',
            image='courses/guide-course.jpg',
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='Guide lesson',
            video_url='',
            content='',
        )
        guide = self.add_pdf_guide(lesson)
        self.approve_student_course(course)
        assignment = Assignment.objects.create(
            lesson=lesson,
            title='Lesson task',
            description='',
            assignment_type='text',
        )

        response = self.client.post(
            reverse('add_assignment_submission', args=[assignment.id]),
            {'message': 'My answer'},
        )

        self.assertRedirects(
            response,
            reverse('lesson_detail', args=[lesson.id]),
        )
        self.assertFalse(
            AssignmentSubmission.objects.filter(
                assignment=assignment,
                student=self.student,
            ).exists()
        )

        self.complete_pdf_guide(lesson, guide, 1)
        response = self.client.get(
            reverse('add_assignment_submission', args=[assignment.id])
        )
        self.assertEqual(response.status_code, 200)

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="test-model",
    )
    @patch("main.services.ai_assignment_grader.requests.post")
    @patch(
        "main.views.assignment_views.requires_guide_completion",
        return_value=False,
    )
    def test_assignment_submission_is_immediately_ai_graded(
        self,
        _requires_guide_completion,
        post,
    ):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="",
        )
        self.approve_student_course(course)
        assignment = Assignment.objects.create(
            lesson=lesson,
            title="Variables",
            description="Explain a Python variable.",
            assignment_type="text",
        )
        generated_result = {
            "score": 4,
            "feedback": "Javobingiz asosan to‘g‘ri.",
            "misunderstood": ["Qiymat va o‘zgaruvchi nomini farqlang."],
            "resources": [{
                "title": "Python tutorial",
                "url": "https://docs.python.org/3/tutorial/",
                "reason": "O‘zgaruvchilarni chuqurroq o‘rganish uchun.",
            }],
        }
        api_response = Mock()
        api_response.status_code = 200
        api_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps(generated_result),
                },
            }],
        }
        post.return_value = api_response

        response = self.client.post(
            reverse("add_assignment_submission", args=[assignment.id]),
            {"message": "A variable stores a value."},
        )

        self.assertRedirects(
            response,
            reverse("lesson_detail", args=[lesson.id]),
        )
        submission = AssignmentSubmission.objects.get(
            assignment=assignment,
            student=self.student,
        )
        self.assertEqual(submission.ai_score, 4)
        self.assertEqual(submission.score, 4)
        self.assertEqual(submission.status, "checked")
        self.assertIsNotNone(submission.ai_graded_at)
        self.assertIn("Qiymat va o‘zgaruvchi nomini farqlang.", submission.ai_feedback)
        self.assertEqual(
            submission.ai_resources[0]["url"],
            "https://docs.python.org/3/tutorial/",
        )
        request_payload = post.call_args.kwargs["json"]
        self.assertEqual(request_payload["model"], "test-model")
        self.assertIn("A variable stores a value.", request_payload["messages"][1]["content"])

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="test-model",
    )
    @patch("main.services.ai_assignment_grader.requests.post")
    @patch(
        "main.views.assignment_views.requires_guide_completion",
        return_value=False,
    )
    def test_assignment_allows_three_attempts_with_progressive_score_reduction(
        self,
        _requires_guide_completion,
        post,
    ):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="",
        )
        self.approve_student_course(course)
        assignment = Assignment.objects.create(
            lesson=lesson,
            title="Variables",
            description="Explain a Python variable.",
            assignment_type="text",
        )
        api_response = Mock()
        api_response.status_code = 200
        api_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "score": 4,
                        "feedback": "Good answer.",
                        "misunderstood": [],
                        "resources": [],
                    }),
                },
            }],
        }
        post.return_value = api_response
        submit_url = reverse(
            "add_assignment_submission",
            args=[assignment.id],
        )

        for attempt_number in range(1, 4):
            response = self.client.post(
                submit_url,
                {"message": f"Attempt {attempt_number} answer."},
            )
            self.assertEqual(response.status_code, 302)
            if attempt_number < 3:
                with patch(
                    "main.views.lesson_views.requires_guide_completion",
                    return_value=False,
                ), patch(
                    "main.views.lesson_views.can_access_lesson_by_progress",
                    return_value=True,
                ):
                    lesson_response = self.client.get(
                        reverse("lesson_detail", args=[lesson.id])
                    )
                self.assertContains(
                    lesson_response,
                    f"{attempt_number + 1}-urinishni yuborish",
                )

        submissions = list(
            AssignmentSubmission.objects.filter(
                assignment=assignment,
                student=self.student,
            ).order_by("attempt_number")
        )
        self.assertEqual(
            [
                (submission.attempt_number, submission.unadjusted_score, submission.score)
                for submission in submissions
            ],
            [(1, 4, 4), (2, 4, 3), (3, 4, 2)],
        )

        self.client.post(
            submit_url,
            {"message": "Fourth attempt must be rejected."},
        )
        self.assertEqual(
            AssignmentSubmission.objects.filter(
                assignment=assignment,
                student=self.student,
            ).count(),
            3,
        )
        self.assertEqual(post.call_count, 3)

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="test-model",
    )
    @patch("main.services.ai_assignment_grader.requests.post")
    @patch(
        "main.views.assignment_views.requires_guide_completion",
        return_value=False,
    )
    def test_submission_is_kept_for_teacher_if_ai_service_fails(
        self,
        _requires_guide_completion,
        post,
    ):
        self.client.force_login(self.student)
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="",
        )
        self.approve_student_course(course)
        assignment = Assignment.objects.create(
            lesson=lesson,
            title="Variables",
            description="Explain a Python variable.",
            assignment_type="text",
        )
        api_response = Mock()
        api_response.status_code = 402
        post.return_value = api_response

        response = self.client.post(
            reverse("add_assignment_submission", args=[assignment.id]),
            {"message": "A variable stores a value."},
        )

        self.assertRedirects(
            response,
            reverse("lesson_detail", args=[lesson.id]),
        )
        submission = AssignmentSubmission.objects.get(
            assignment=assignment,
            student=self.student,
        )
        self.assertEqual(submission.status, "pending")
        self.assertIsNone(submission.ai_score)

    def test_teacher_assignment_form_offers_ai_generation(self):
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="For sikli",
        )
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse("teacher_assignment_add", args=[lesson.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Vazifani AI bilan yaratish")
        self.assertContains(
            response,
            reverse("generate_ai_assignment"),
        )
        self.assertContains(response, 'data-ai-level-preference')
        self.assertContains(response, 'data-ai-question-count')
        self.assertContains(
            response,
            "/static/js/ai_assignment_generator.js?v=3",
        )
        self.assertNotContains(response, 'name="available_at"')
        self.assertNotContains(response, 'name="deadline"')
        self.assertNotContains(response, 'name="target_class_name"')

    def test_teacher_assignment_edit_form_hides_schedule_timing_fields(self):
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="For sikli",
        )
        assignment = Assignment.objects.create(
            lesson=lesson,
            title="Variables",
            description="Explain a Python variable.",
            assignment_type="text",
        )
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse("teacher_assignment_edit", args=[assignment.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="available_at"')
        self.assertNotContains(response, 'name="deadline"')
        self.assertNotContains(response, 'name="target_class_name"')

    def test_teacher_assignment_post_cannot_set_schedule_timing(self):
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="For sikli",
        )
        self.client.force_login(self.teacher)
        assignment_data = {
            "combined_html": "<h2>Vazifa nomi</h2><p>Vazifa tavsifi</p>",
            "assignment_type": "text",
            "score": "5",
            "level": "easy",
            "available_at": "2026-12-01T10:40",
            "deadline": "2026-12-02T13:40",
            "target_class_name": "9-Z",
        }

        response = self.client.post(
            reverse("teacher_assignment_add", args=[lesson.id]),
            assignment_data,
        )

        self.assertEqual(response.status_code, 302)
        assignment = Assignment.objects.get(
            lesson=lesson,
            title="Vazifa nomi",
        )
        self.assertIsNone(assignment.available_at)
        self.assertIsNone(assignment.deadline)
        self.assertEqual(assignment.target_class_name, "")

        response = self.client.post(
            reverse("teacher_assignment_edit", args=[assignment.id]),
            assignment_data,
        )

        self.assertEqual(response.status_code, 302)
        assignment.refresh_from_db()
        self.assertIsNone(assignment.available_at)
        self.assertIsNone(assignment.deadline)
        self.assertEqual(assignment.target_class_name, "")

    @override_settings(
        AI_PROVIDER="groq",
        GROQ_API_KEY="gsk_test-key",
        GROQ_MODEL="openai/gpt-oss-120b",
    )
    @patch("main.services.ai_assignment_generator.requests.post")
    def test_teacher_can_generate_assignment_type_and_difficulty(self, post):
        course = Course.objects.create(
            title="Python course",
            description="",
            image="courses/python-course.jpg",
            teacher=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title="Python lesson",
            video_url="https://example.com/video",
            content="For sikli",
        )
        api_response = Mock()
        api_response.status_code = 200
        api_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "title": "Juft sonlar yig‘indisi",
                        "instructions": "Har bir masala uchun Python’dan foydalaning.",
                        "problems": [
                            "1 dan 10 gacha juft sonlar yig‘indisini toping.",
                            "1 dan 20 gacha toq sonlar sonini hisoblang.",
                        ],
                        "rubric": "Har bir masala uchun 2.5 ball.",
                        "assignment_type": "code",
                        "level": "medium",
                    }),
                },
            }],
        }
        post.return_value = api_response
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("generate_ai_assignment"),
            data=json.dumps({
                "lesson_id": lesson.id,
                "topic": "For siklida juft sonlar",
                "question_count": 2,
                "level_preference": "auto",
                "score": 5,
                "draft_title": "Juft sonlar",
                "draft_description": "For siklini ishlating.",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["assignment"]["assignment_type"], "code")
        self.assertEqual(response.json()["assignment"]["level"], "medium")
        self.assertEqual(response.json()["assignment"]["score"], 5)
        self.assertEqual(response.json()["assignment"]["question_count"], 2)
        description = response.json()["assignment"]["description"]
        self.assertIn("1. 1 dan 10 gacha juft sonlar", description)
        self.assertIn("2. 1 dan 20 gacha toq sonlar", description)
        self.assertIn(
            "For siklida juft sonlar",
            post.call_args.kwargs["json"]["messages"][1]["content"],
        )
        self.assertIn(
            "For siklini ishlating.",
            post.call_args.kwargs["json"]["messages"][1]["content"],
        )
        self.assertIn(
            "Aynan 2 ta mustaqil masala yoki savol tuz.",
            post.call_args.kwargs["json"]["messages"][1]["content"],
        )
        self.assertIn(
            '"problems":["1-masala yoki savol","2-masala yoki savol"]',
            post.call_args.kwargs["json"]["messages"][1]["content"],
        )
        self.assertEqual(
            post.call_args.args[0],
            "https://api.groq.com/openai/v1/chat/completions",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer gsk_test-key",
        )
        self.assertEqual(post.call_args.kwargs["json"]["model"], "openai/gpt-oss-120b")
        self.assertEqual(
            post.call_args.kwargs["json"]["max_completion_tokens"],
            3000,
        )

    def test_ai_statistics_counts_only_students(self):
        response = self.client.get(reverse('ai_statistics'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['students_count'], 1)
        self.assertNotContains(response, 'TOP Talabalar')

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

        response = self.client.post(
            reverse('admin_enrollment_approve', args=[enrollment.id])
        )

        self.assertRedirects(response, reverse('admin_course_requests'))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, 'approved')
        send_message.assert_called_once()


class ScheduleDeadlineTest(TestCase):
    def test_schedule_exam_and_project_choices_are_saved_without_granting_access(self):
        teacher = User.objects.create_user(username='schedule_activity_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        course = Course.objects.create(title='C++', teacher=teacher)
        student = User.objects.create_user(username='schedule_activity_student')
        student.userprofile.class_name = '7-B'
        student.userprofile.save()
        exam = CourseExam.objects.create(course=course, group_number=1, title='Birinchi imtihon')
        project = CourseProject.objects.create(
            course=course, group_number=1, title='Kassa loyihasi',
            theory='Nazariya', description='Topshiriq', solution='Yechim',
        )
        for number in range(1, 6):
            Lesson.objects.create(
                course=course, title=f'Mavzu {number}',
                content='Dars', order=number,
            )
        self.client.force_login(teacher)
        form = self.client.get(reverse('schedule_add'))
        self.assertContains(form, 'Birinchi imtihon')
        self.assertContains(form, 'Kassa loyihasi')
        self.assertNotContains(form, 'id="deadline-field" hidden')
        html = form.content.decode()
        self.assertLess(html.index('Mavzu 4'), html.index('Birinchi imtihon'))
        self.assertLess(html.index('Kassa loyihasi'), html.index('Mavzu 5'))

        for period, activity, field, title in (
            (1, f'exam:{exam.id}', 'exam_id', exam.title),
            (2, f'project:{project.id}', 'project_id', project.title),
        ):
            response = self.client.post(reverse('schedule_add'), {
                'weekday': '5', 'schedule_date': '2026-12-11',
                'period': str(period), 'start_time': '08:00', 'end_time': '08:45',
                'course': str(course.id), 'class_name': '7-B', 'lesson': activity,
                'auto_assignment': 'on', 'is_active': 'on', 'deadline_days': '7',
            })
            self.assertRedirects(response, reverse('schedule_list'))
            schedule = ClassSchedule.objects.get(teacher=teacher, period=period)
            self.assertEqual(getattr(schedule, field), exam.id if field == 'exam_id' else project.id)
            self.assertIsNone(schedule.lesson_id)
            self.assertFalse(schedule.auto_assignment)
            self.assertFalse(schedule.assignments.exists())
            edit = self.client.get(reverse('schedule_edit', args=[schedule.id]))
            self.assertContains(edit, f'value="{activity}" data-course="{course.id}" selected')
            self.assertContains(edit, title)
            self.assertContains(edit, 'id="deadline-field" hidden')
        self.assertFalse(CourseExamClassPermission.objects.exists())
        self.assertFalse(CourseProjectClassPermission.objects.exists())
        schedule_list = self.client.get(reverse('schedule_list'))
        self.assertContains(schedule_list, exam.title)
        self.assertContains(schedule_list, project.title)
        self.client.force_login(student)
        student_schedule = self.client.get(reverse('student_schedule'))
        self.assertContains(student_schedule, exam.title)
        self.assertContains(student_schedule, project.title)

    def test_schedule_rejects_activity_from_another_course(self):
        teacher = User.objects.create_user(username='schedule_validation_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        course = Course.objects.create(title='C++', teacher=teacher)
        other_course = Course.objects.create(title='Python', teacher=teacher)
        exam = CourseExam.objects.create(
            course=other_course, group_number=1, title='Boshqa imtihon',
        )
        self.client.force_login(teacher)
        response = self.client.post(reverse('schedule_add'), {
            'weekday': '5', 'schedule_date': '2026-12-11',
            'period': '1', 'start_time': '08:00', 'end_time': '08:45',
            'course': str(course.id), 'class_name': '7-B', 'lesson': f'exam:{exam.id}',
            'is_active': 'on',
        })
        self.assertContains(response, 'Tanlangan imtihon kursga tegishli emas.')
        self.assertFalse(ClassSchedule.objects.exists())

    def test_edit_lesson_schedule_to_project_hides_old_assignment(self):
        teacher = User.objects.create_user(username='schedule_edit_activity_teacher')
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        student = User.objects.create_user(username='schedule_edit_activity_student')
        student.userprofile.class_name = '7-B'
        student.userprofile.save()
        course = Course.objects.create(title='C++', teacher=teacher)
        lesson = Lesson.objects.create(course=course, title='Dars', content='Dars')
        project = CourseProject.objects.create(
            course=course, group_number=1, title='Kassa',
            theory='Nazariya', description='Topshiriq', solution='Yechim',
        )
        schedule = ClassSchedule.objects.create(
            teacher=teacher, course=course, lesson=lesson, weekday=5, period=1,
            schedule_date=date(2026, 12, 11), start_time=time(8, 0), end_time=time(8, 45),
            subject='C++', class_name='7-B',
        )
        generate_schedule_assignments(schedule)
        self.assertTrue(schedule.assignments.exists())
        self.client.force_login(teacher)
        response = self.client.post(reverse('schedule_edit', args=[schedule.id]), {
            'weekday': '5', 'schedule_date': '2026-12-11',
            'period': '1', 'start_time': '08:00', 'end_time': '08:45',
            'course': str(course.id), 'class_name': '7-B',
            'lesson': f'project:{project.id}', 'auto_assignment': 'on', 'is_active': 'on',
        })
        self.assertRedirects(response, reverse('schedule_list'))
        schedule.refresh_from_db()
        self.assertEqual(schedule.project_id, project.id)
        self.assertIsNone(schedule.lesson_id)
        self.assertFalse(schedule.auto_assignment)
        self.client.force_login(student)
        student_schedule = self.client.get(reverse('student_schedule'))
        self.assertContains(student_schedule, 'Amaliy loyiha: Kassa')
        self.assertEqual(student_schedule.context['schedule_cards'][0]['assignments'], [])

    def test_schedule_can_create_multiple_selected_assignments(self):
        teacher = User.objects.create_user(
            username='multi_schedule_teacher',
            password='test',
        )
        teacher.userprofile.role = 'teacher'
        teacher.userprofile.save()
        course = Course.objects.create(
            title='C++',
            description='C++ kursi',
            teacher=teacher,
        )
        lesson = Lesson.objects.create(
            course=course,
            title='C++ dasturlash tiliga kirish',
            video_url='https://example.com/video',
            content='Mavzu',
        )
        templates = [
            Assignment.objects.create(
                lesson=lesson,
                title=title,
                description=f'{title} tavsifi',
                assignment_type='text',
            )
            for title in ('Birinchi vazifa', 'Ikkinchi vazifa')
        ]
        self.client.force_login(teacher)

        form_response = self.client.get(reverse('schedule_add'))
        self.assertContains(
            form_response,
            'name="assignment_templates"',
        )
        self.assertContains(form_response, 'multiple')

        response = self.client.post(
            reverse('schedule_add'),
            {
                'weekday': '5',
                'schedule_date': '2026-12-11',
                'period': '1',
                'start_time': '08:00',
                'end_time': '08:45',
                'course': str(course.id),
                'class_name': '7-B',
                'lesson': str(lesson.id),
                'assignment_templates': [
                    str(template.id) for template in templates
                ],
                'deadline_days': '3',
                'auto_assignment': 'on',
                'is_active': 'on',
            },
        )

        self.assertEqual(response.status_code, 302)
        schedule = ClassSchedule.objects.get(teacher=teacher)
        self.assertSetEqual(
            set(schedule.assignment_templates.values_list('id', flat=True)),
            {template.id for template in templates},
        )
        scheduled_assignments = list(
            schedule.assignments.filter(scheduled_for=date(2026, 12, 11))
        )
        self.assertSetEqual(
            {assignment.schedule_template_id for assignment in scheduled_assignments},
            {template.id for template in templates},
        )
        self.assertEqual(len(scheduled_assignments), 2)

        edit_response = self.client.get(
            reverse('schedule_edit', args=[schedule.id])
        )
        self.assertCountEqual(
            edit_response.context['selected_assignment_ids'],
            [str(template.id) for template in templates],
        )

        student = User.objects.create_user(username='multi_schedule_student')
        student.userprofile.class_name = '7-B'
        student.userprofile.save()
        self.client.force_login(student)
        student_response = self.client.get(reverse('student_schedule'))
        self.assertEqual(
            len(student_response.context['schedule_cards'][0]['assignments']),
            2,
        )
        scheduled_items = student_response.context['schedule_cards'][0][
            'assignments'
        ]
        for item in scheduled_items:
            self.assertContains(
                student_response,
                (
                    f'href="{reverse("lesson_detail", args=[lesson.id])}'
                    f'?assignment={item["assignment"].id}#assignments"'
                ),
            )

    def test_one_day_deadline_starts_from_schedule_date(self):
        teacher = User.objects.create_user(
            username='schedule_teacher',
            password='test',
        )
        course = Course.objects.create(
            title='C++',
            description='C++ kursi',
        )
        lesson = Lesson.objects.create(
            course=course,
            title='C++ dasturlash tiliga kirish',
            video_url='https://example.com/video',
            content='Mavzu',
        )
        schedule = ClassSchedule.objects.create(
            teacher=teacher,
            course=course,
            weekday=4,
            period=1,
            schedule_date=date(2026, 12, 10),
            start_time=time(8, 37),
            end_time=time(8, 40),
            subject='C++',
            class_name='7-B',
            lesson=lesson,
            deadline_days=1,
        )

        generate_schedule_assignments(schedule, weeks=1)
        assignment = schedule.assignments.first()

        self.assertIsNotNone(assignment)
        self.assertEqual(assignment.scheduled_for, date(2026, 12, 10))
        self.assertEqual(
            timezone.localtime(assignment.deadline).date(),
            date(2026, 12, 11),
        )
