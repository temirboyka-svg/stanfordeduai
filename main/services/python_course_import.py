import io
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from PIL import Image, ImageDraw
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from main.models import Assignment, Course, CourseExam, CourseProject, Lesson, LessonMaterial
from quiz.models import AnswerOption, Question, Quiz


def _validate_group(group):
    group_number = group.get('group_number')
    if type(group_number) is not int or not 1 <= group_number <= 45:
        raise ValueError('Guruh raqami 1 dan 45 gacha bo‘lishi kerak.')
    lessons = group.get('lessons', [])
    start = (group_number - 1) * 4 + 1
    if [item.get('order') for item in lessons] != list(range(start, start + 4)):
        raise ValueError('Guruhda tartib bilan to‘rtta dars bo‘lishi kerak.')
    for lesson in lessons:
        if not lesson.get('title') or not lesson.get('guide'):
            raise ValueError('Har bir darsning nomi va qo‘llanmasi bo‘lishi kerak.')
        assignments = lesson.get('assignments', [])
        questions = lesson.get('questions', [])
        if len(assignments) != 5 or any(
            len(item) != 2 or not all(item) for item in assignments
        ):
            raise ValueError('Har bir darsda beshta masala bo‘lishi kerak.')
        if len(questions) != 10 or any(
            len(item) != 2 or not item[0] or len(item[1]) != 4
            or not all(item[1]) or len(set(item[1])) != 4
            for item in questions
        ):
            raise ValueError('Har bir darsda to‘rtta variantli o‘nta test bo‘lishi kerak.')
    project = group.get('project', {})
    if not all(project.get(field) for field in ('title', 'theory', 'description', 'solution')):
        raise ValueError('Loyiha ma’lumotlari to‘liq emas.')


def _guide_pdf(lesson):
    font_path = Path(reportlab.__file__).parent / 'fonts' / 'Vera.ttf'
    if not font_path.is_file():
        raise ValueError('PDF yaratish uchun Vera shrift fayli topilmadi.')
    if 'PythonCourseVera' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('PythonCourseVera', str(font_path)))
    output = io.BytesIO()
    document = SimpleDocTemplate(output, title=lesson['title'])
    heading = ParagraphStyle(
        'PythonCourseHeading', fontName='PythonCourseVera',
        fontSize=15, leading=20, textColor=colors.HexColor('#1e40af'),
        alignment=TA_LEFT,
    )
    body = ParagraphStyle(
        'PythonCourseBody', fontName='PythonCourseVera',
        fontSize=10.5, leading=16, spaceAfter=8,
    )
    story = [Paragraph(escape(lesson['title']), heading), Spacer(1, 14)]
    for paragraph in lesson['guide'].split('\n\n'):
        lines = []
        for line in paragraph.split('\n'):
            indentation = len(line) - len(line.lstrip(' '))
            lines.append('&nbsp;' * indentation + escape(line[indentation:]))
        story.append(Paragraph('<br/>'.join(lines), body))
    document.build(story)
    return output.getvalue()


def _course_image():
    output = io.BytesIO()
    image = Image.new('RGB', (800, 450), '#1e3a5f')
    drawing = ImageDraw.Draw(image)
    drawing.rounded_rectangle((230, 110, 570, 340), radius=35, fill='#3974a0')
    drawing.text((365, 215), 'PYTHON', fill='white', anchor='mm')
    image.save(output, format='PNG')
    return output.getvalue()


def import_python_course_group(group, teacher_username):
    _validate_group(group)
    teacher = User.objects.filter(
        username=teacher_username, userprofile__role='teacher',
    ).first()
    if teacher is None:
        raise ValueError('O‘qituvchi akkaunti topilmadi.')

    pdfs = [_guide_pdf(lesson) for lesson in group['lessons']]
    group_number = group['group_number']
    saved_files = []
    completed = False
    try:
        with transaction.atomic():
            courses = list(Course.objects.select_for_update().filter(title__iexact='Python darsi'))
            if group_number == 1:
                if courses:
                    raise ValueError('Python darsi kursi allaqachon mavjud; hech narsa o‘zgartirilmadi.')
                image_name = default_storage.save(
                    'courses/python_course.png', ContentFile(_course_image()),
                )
                saved_files.append(image_name)
                course = Course.objects.create(
                    teacher=teacher,
                    title='Python darsi',
                    description='Python dasturlashni boshlang‘ich darajadan o‘rganish kursi.',
                    image=image_name,
                    show_compiler=True,
                )
            else:
                if len(courses) != 1:
                    raise ValueError('Bitta mavjud Python darsi kursi talab qilinadi.')
                course = courses[0]
                if course.teacher_id != teacher.id or not course.show_compiler or course.show_cpp_compiler:
                    raise ValueError('Kurs o‘qituvchisi yoki compiler sozlamalari mos emas.')
                actual_orders = list(
                    Lesson.objects.filter(course=course).order_by('order').values_list('order', flat=True)
                )
                expected_orders = list(range(1, (group_number - 1) * 4 + 1))
                if actual_orders != expected_orders:
                    raise ValueError('Oldingi darslar to‘liq emas yoki yangi guruh allaqachon mavjud.')
                expected_groups = list(range(1, group_number))
                if (
                    list(CourseExam.objects.filter(course=course).order_by('group_number')
                         .values_list('group_number', flat=True)) != expected_groups
                    or list(CourseProject.objects.filter(course=course).order_by('group_number')
                            .values_list('group_number', flat=True)) != expected_groups
                ):
                    raise ValueError('Oldingi imtihon yoki loyihalar to‘liq emas.')
            for lesson_data, pdf in zip(group['lessons'], pdfs):
                lesson = Lesson.objects.create(
                    course=course,
                    order=lesson_data['order'],
                    title=lesson_data['title'],
                    content='PDF qo‘llanmani o‘qing, beshta masalani bajaring va testni ishlang.',
                )
                pdf_name = default_storage.save(
                    f"materials/python_{lesson.order:03d}.pdf",
                    ContentFile(pdf),
                )
                saved_files.append(pdf_name)
                LessonMaterial.objects.create(
                    lesson=lesson, title=lesson.title, file=pdf_name,
                )
                for index, (title, description) in enumerate(lesson_data['assignments']):
                    Assignment.objects.create(
                        lesson=lesson, title=title, description=description,
                        assignment_type='code', score=5,
                        level=('easy', 'easy', 'medium', 'medium', 'hard')[index],
                    )
                quiz = Quiz.objects.create(
                    lesson=lesson, title=f"{lesson.order}-dars testi",
                    passing_score=60, is_active=True,
                )
                for number, (title, options) in enumerate(lesson_data['questions'], start=1):
                    question = Question.objects.create(
                        quiz=quiz, title=title, question_type='single', order=number,
                    )
                    offset = (lesson.order + number) % len(options)
                    for position in range(len(options)):
                        index = (position + offset) % len(options)
                        AnswerOption.objects.create(
                            question=question, text=options[index],
                            is_correct=index == 0, order=position + 1,
                        )
            exam = CourseExam.objects.create(
                course=course, group_number=group_number, title=f'{group_number}-imtihon: Python',
            )
            CourseProject.objects.create(
                course=course, group_number=group_number, **group['project'],
            )
        completed = True
        return course, exam
    finally:
        if not completed:
            for name in saved_files:
                default_storage.delete(name)
