import io
import re
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from PIL import Image, ImageDraw
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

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


def _guide_pdf(lesson, *, language='python'):
    if language not in {'python', 'cpp'}:
        raise ValueError(f"Noma'lum qo'llanma tili: {language}")
    font_dir = Path(reportlab.__file__).parent / 'fonts'
    for name, filename in (
        ('PythonCourseVera', 'Vera.ttf'),
        ('PythonCourseVeraBold', 'VeraBd.ttf'),
    ):
        font_path = font_dir / filename
        if not font_path.is_file():
            raise ValueError(f'PDF yaratish uchun {filename} shrift fayli topilmadi.')
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(font_path)))
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output, title=lesson['title'], leftMargin=54, rightMargin=54,
        topMargin=58, bottomMargin=54,
    )
    styles = {
        'title': ParagraphStyle(
            'PythonCourseHeading', fontName='PythonCourseVeraBold',
            fontSize=18, leading=25, textColor=colors.HexColor('#16365d'),
            spaceAfter=16,
        ),
        'section': ParagraphStyle(
            'PythonCourseSection', fontName='PythonCourseVeraBold',
            fontSize=12.5, leading=18, textColor=colors.HexColor('#175492'),
            spaceBefore=12, spaceAfter=7, keepWithNext=True,
        ),
        'body': ParagraphStyle(
            'PythonCourseBody', fontName='PythonCourseVera',
            fontSize=10.5, leading=16.5, textColor=colors.HexColor('#243247'),
            spaceAfter=9,
        ),
        'label': ParagraphStyle(
            'PythonCourseLabel', fontName='PythonCourseVeraBold',
            fontSize=8, leading=12, textColor=colors.HexColor('#365e83'),
            spaceBefore=5, spaceAfter=12, keepWithNext=True,
        ),
        'code': ParagraphStyle(
            'PythonCourseCode', fontName='Courier', fontSize=9.3, leading=14,
            textColor=colors.HexColor('#142a43'), backColor=colors.HexColor('#edf4fb'),
            borderColor=colors.HexColor('#d2e3f2'), borderWidth=0.5,
            borderPadding=9, spaceAfter=10,
        ),
        'unicode_code': ParagraphStyle(
            'PythonCourseUnicodeCode', fontName='PythonCourseVera',
            fontSize=9.3, leading=14, textColor=colors.HexColor('#142a43'),
            backColor=colors.HexColor('#edf4fb'), borderColor=colors.HexColor('#d2e3f2'),
            borderWidth=0.5, borderPadding=9, spaceAfter=10,
        ),
        'example': ParagraphStyle(
            'PythonCourseExample', fontName='PythonCourseVera',
            fontSize=10, leading=15, textColor=colors.HexColor('#244436'),
            backColor=colors.HexColor('#f0f8f2'), borderColor=colors.HexColor('#d8eadd'),
            borderWidth=0.5, borderPadding=9, spaceAfter=10,
        ),
        'note': ParagraphStyle(
            'PythonCourseNote', fontName='PythonCourseVera',
            fontSize=10.5, leading=16.5, textColor=colors.HexColor('#553d1a'),
            backColor=colors.HexColor('#fff8e6'), borderColor=colors.HexColor('#f1dfa9'),
            borderWidth=0.5, borderPadding=10, spaceAfter=10,
        ),
    }

    def page_decoration(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor('#d9e6f2'))
        canvas.line(doc.leftMargin, doc.height + doc.topMargin + 15,
                    doc.pagesize[0] - doc.rightMargin, doc.height + doc.topMargin + 15)
        canvas.setFont('PythonCourseVera', 8)
        canvas.setFillColor(colors.HexColor('#64748b'))
        canvas.drawString(
            doc.leftMargin, doc.pagesize[1] - 33,
            'PYTHON DARSI' if language == 'python' else 'C++ DARSI',
        )
        canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 30, str(doc.page))
        canvas.restoreState()

    story = [Paragraph(escape(lesson['title']), styles['title'])]
    labels = {'python': 'PYTHON KODI', 'cpp': 'C++ KODI', 'input': 'KIRISH', 'output': 'NATIJA'}
    for kind, text in _guide_blocks(lesson['guide']):
        if kind == 'heading':
            story.append(Paragraph(_guide_inline(text), styles['section']))
        elif kind == 'note':
            story.append(Paragraph(_guide_inline(text), styles['note']))
        elif kind in labels:
            story.append(Paragraph(labels[kind], styles['label']))
            if kind in {'python', 'cpp'}:
                style = styles['code'] if text.isascii() else styles['unicode_code']
                lines = []
                for line in text.split('\n'):
                    escaped = escape(line.expandtabs(4)).replace(' ', '&nbsp;')
                    if ((kind == 'python' and line.lstrip().startswith('#'))
                            or (kind == 'cpp' and line.lstrip().startswith('//'))):
                        escaped = f'<font color="#557965">{escaped}</font>'
                    lines.append(escaped or '&nbsp;')
                story.append(Paragraph('<br/>'.join(lines), style))
            else:
                story.append(Paragraph(
                    '<br/>'.join(
                        escape(line.expandtabs(4)).replace(' ', '&nbsp;') or '&nbsp;'
                        for line in text.split('\n')
                    ),
                    styles['example'],
                ))
        else:
            story.append(Paragraph(
                '<br/>'.join(_guide_inline(line) for line in text.split('\n')),
                styles['body'],
            ))
    document.build(story, onFirstPage=page_decoration, onLaterPages=page_decoration)
    return output.getvalue()


def _guide_inline(text):
    parts = re.split(r'(`[^`\n]+`)', text)
    rendered = []
    for part in parts:
        if part.startswith('`') and part.endswith('`') and len(part) > 2:
            value = part[1:-1]
            font = 'Courier' if value.isascii() else 'PythonCourseVera'
            rendered.append(f'<font name="{font}" color="#174f7d">{escape(value)}</font>')
        else:
            rendered.append(escape(part))
    return ''.join(rendered)


def _guide_blocks(guide):
    """Parse ## headings, > notes and fenced python/cpp/input/output blocks; allow plain text."""
    lines = guide.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith('## '):
            yield 'heading', line[3:]
            index += 1
        elif line.startswith('> '):
            yield 'note', line[2:]
            index += 1
        elif line.startswith('```'):
            kind = line[3:]
            if kind not in {'python', 'cpp', 'input', 'output'}:
                raise ValueError(f"Noma'lum qo'llanma bloki: {line}")
            index += 1
            block = []
            while index < len(lines) and lines[index] != '```':
                block.append(lines[index])
                index += 1
            if index == len(lines):
                raise ValueError(f"Qo'llanma bloki yopilmagan: {kind}")
            if not block:
                raise ValueError(f"Qo'llanma bloki bo'sh: {kind}")
            yield kind, '\n'.join(block)
            index += 1
        else:
            paragraph = []
            while index < len(lines) and lines[index].strip() and not lines[index].startswith(
                ('## ', '> ', '```')
            ):
                paragraph.append(lines[index])
                index += 1
            yield 'body', '\n'.join(paragraph)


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
