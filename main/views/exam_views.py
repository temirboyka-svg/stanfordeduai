import random

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from main.models import (
    Assignment,
    Course,
    CourseEnrollment,
    CourseExam,
    CourseExamAttempt,
    CourseExamClassPermission,
    Lesson,
    UserProfile,
)
from main.constants import LESSONS_PER_COURSE_GROUP
from main.permissions import (
    is_student,
    owns_course_or_superuser,
    teacher_or_superuser_required,
)
from main.services.lesson_progression import get_lesson_assignments
from quiz.models import Question as QuizQuestion


EXAM_QUESTION_COUNT = 10
EXAM_ASSIGNMENT_COUNT = 5


def _group_lessons(course, group_number):
    start = (group_number - 1) * LESSONS_PER_COURSE_GROUP
    return list(
        Lesson.objects.filter(course=course)
        .order_by('order', 'id')[start:start + LESSONS_PER_COURSE_GROUP]
    )


def _question_pool(lessons):
    return list(
        QuizQuestion.objects.filter(
            quiz__lesson__in=lessons,
            quiz__is_active=True,
            is_active=True,
            question_type__in=('single', 'multiple', 'true_false'),
            options__is_correct=True,
        ).distinct()
    )


def _assignment_pool(lessons, user):
    assignment_ids = set()
    assignments = []
    for lesson in lessons:
        for assignment in get_lesson_assignments(lesson, user):
            if assignment.id not in assignment_ids:
                assignments.append(assignment)
                assignment_ids.add(assignment.id)
    return assignments


def _has_exam_access(user, exam):
    enrollment = CourseEnrollment.objects.filter(
        student=user,
        course=exam.course,
        status='approved',
    ).exists()
    class_name = getattr(
        getattr(user, 'userprofile', None),
        'class_name',
        '',
    ).strip()
    return bool(
        is_student(user)
        and enrollment
        and class_name
        and exam.is_active
        and CourseExamClassPermission.objects.filter(
            exam=exam,
            class_name__iexact=class_name,
        ).exists()
    )


@teacher_or_superuser_required
def teacher_course_exams(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    lessons = list(Lesson.objects.filter(course=course).order_by('order', 'id'))
    group_count = len(lessons) // LESSONS_PER_COURSE_GROUP
    exams = list(
        CourseExam.objects.filter(course=course).prefetch_related(
            'class_permissions',
        )
    )
    existing_groups = {exam.group_number for exam in exams}
    groups = []
    for group_number in range(1, group_count + 1):
        group_lessons = lessons[
            (group_number - 1) * LESSONS_PER_COURSE_GROUP:
            group_number * LESSONS_PER_COURSE_GROUP
        ]
        groups.append({
            'number': group_number,
            'lessons': group_lessons,
            'question_count': len(_question_pool(group_lessons)),
            'assignment_count': len(_assignment_pool(group_lessons, request.user)),
            'exists': group_number in existing_groups,
        })

    class_names = UserProfile.objects.filter(
        user__courseenrollment__course=course,
        user__courseenrollment__status='approved',
    ).exclude(
        class_name='',
    ).values_list(
        'class_name',
        flat=True,
    ).distinct().order_by('class_name')

    return render(
        request,
        'teacher_panel/course_exams.html',
        {
            'course': course,
            'exams': exams,
            'groups': groups,
            'class_names': class_names,
        },
    )


@teacher_or_superuser_required
@require_POST
def teacher_exam_add(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    group_number = request.POST.get('group_number', '')
    try:
        group_number = int(group_number)
    except (TypeError, ValueError):
        group_number = 0

    group_count = (
        Lesson.objects.filter(course=course).count()
        // LESSONS_PER_COURSE_GROUP
    )
    title = request.POST.get('title', '').strip()
    if not 1 <= group_number <= group_count:
        messages.error(request, 'Imtihon uchun 4 ta darsli mavzu guruhini tanlang.')
    elif not title:
        messages.error(request, 'Imtihon nomini kiriting.')
    elif CourseExam.objects.filter(course=course, group_number=group_number).exists():
        messages.error(request, 'Bu darslar guruhi uchun imtihon allaqachon yaratilgan.')
    else:
        CourseExam.objects.create(
            course=course,
            group_number=group_number,
            title=title,
        )
        messages.success(request, 'Imtihon yaratildi.')
    return redirect('teacher_course_exams', course.id)


@teacher_or_superuser_required
def teacher_exam_edit(request, exam_id):
    exam = get_object_or_404(CourseExam.objects.select_related('course'), id=exam_id)
    if not owns_course_or_superuser(request.user, exam.course):
        return redirect('/')

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        if not title:
            messages.error(request, 'Imtihon nomini kiriting.')
        else:
            exam.title = title
            exam.is_active = request.POST.get('is_active') == 'on'
            exam.save(update_fields=('title', 'is_active'))
            messages.success(request, 'Imtihon yangilandi.')
        return redirect('teacher_course_exams', exam.course_id)

    return redirect('teacher_course_exams', exam.course_id)


@teacher_or_superuser_required
@require_POST
def teacher_exam_delete(request, exam_id):
    exam = get_object_or_404(CourseExam.objects.select_related('course'), id=exam_id)
    if not owns_course_or_superuser(request.user, exam.course):
        return redirect('/')
    course_id = exam.course_id
    exam.delete()
    messages.success(request, 'Imtihon o‘chirildi.')
    return redirect('teacher_course_exams', course_id)


@teacher_or_superuser_required
@require_POST
def teacher_exam_grant_class(request, exam_id):
    exam = get_object_or_404(CourseExam.objects.select_related('course'), id=exam_id)
    if not owns_course_or_superuser(request.user, exam.course):
        return redirect('/')

    class_name = request.POST.get('class_name', '').strip()
    class_exists = UserProfile.objects.filter(
        user__courseenrollment__course=exam.course,
        user__courseenrollment__status='approved',
        class_name__iexact=class_name,
    ).exists()
    if not class_name or not class_exists:
        messages.error(request, 'Kursga tasdiqlangan o‘quvchilari bor sinfni tanlang.')
    else:
        CourseExamClassPermission.objects.get_or_create(
            exam=exam,
            class_name=class_name,
            defaults={'granted_by': request.user},
        )
        messages.success(request, f'{class_name} sinfiga imtihon ochildi.')
    return redirect('teacher_course_exams', exam.course_id)


@teacher_or_superuser_required
@require_POST
def teacher_exam_revoke_class(request, exam_id, permission_id):
    exam = get_object_or_404(CourseExam.objects.select_related('course'), id=exam_id)
    if not owns_course_or_superuser(request.user, exam.course):
        return redirect('/')
    permission = get_object_or_404(
        CourseExamClassPermission,
        id=permission_id,
        exam=exam,
    )
    permission.delete()
    messages.success(request, 'Sinfning imtihon ruxsati bekor qilindi.')
    return redirect('teacher_course_exams', exam.course_id)


@login_required
@require_POST
def course_exam_start(request, exam_id):
    exam = get_object_or_404(
        CourseExam.objects.select_related('course'),
        id=exam_id,
    )
    if not _has_exam_access(request.user, exam):
        messages.error(request, 'Bu imtihonni boshlash uchun o‘qituvchi ruxsati kerak.')
        return redirect('course_detail', exam.course_id)

    lessons = _group_lessons(exam.course, exam.group_number)
    if len(lessons) != LESSONS_PER_COURSE_GROUP:
        messages.error(request, 'Imtihon uchun kerakli darslar topilmadi.')
        return redirect('course_detail', exam.course_id)
    questions = _question_pool(lessons)
    assignments = _assignment_pool(lessons, request.user)
    if len(questions) < EXAM_QUESTION_COUNT or len(assignments) < EXAM_ASSIGNMENT_COUNT:
        messages.error(
            request,
            'Imtihon uchun 10 ta test va 5 ta masala tayyor bo‘lishi kerak.',
        )
        return redirect('course_detail', exam.course_id)

    attempt = CourseExamAttempt.objects.filter(
        exam=exam,
        student=request.user,
        status='started',
    ).first()
    if attempt is None:
        attempt = CourseExamAttempt.objects.create(
            exam=exam,
            student=request.user,
            question_ids=[
                question.id
                for question in random.sample(questions, EXAM_QUESTION_COUNT)
            ],
            assignment_ids=[
                assignment.id
                for assignment in random.sample(assignments, EXAM_ASSIGNMENT_COUNT)
            ],
        )
    return redirect('course_exam_attempt', attempt.id)


def _attempt_content(attempt, submitted_data=None):
    question_map = {
        question.id: question
        for question in QuizQuestion.objects.filter(
            id__in=attempt.question_ids,
        ).prefetch_related('options')
    }
    questions = []
    for question_id in attempt.question_ids:
        question = question_map.get(question_id)
        if question is None:
            continue
        questions.append({
            'question': question,
            'options': list(question.options.all()),
            'answer': (
                submitted_data.get(f'question_{question_id}', [])
                if submitted_data is not None
                else []
            ),
        })

    assignment_map = {
        assignment.id: assignment
        for assignment in Assignment.objects.filter(id__in=attempt.assignment_ids)
    }
    assignments = []
    for assignment_id in attempt.assignment_ids:
        assignment = assignment_map.get(assignment_id)
        if assignment is None:
            continue
        assignments.append({
            'assignment': assignment,
            'answer': (
                submitted_data.get(f'assignment_{assignment_id}', '')
                if submitted_data is not None
                else ''
            ),
        })
    return questions, assignments


@login_required
def course_exam_attempt(request, attempt_id):
    attempt = get_object_or_404(
        CourseExamAttempt.objects.select_related('exam', 'exam__course'),
        id=attempt_id,
        student=request.user,
    )
    exam = attempt.exam
    if not _has_exam_access(request.user, exam):
        messages.error(request, 'Imtihonga kirish ruxsati mavjud emas.')
        return redirect('course_detail', exam.course_id)

    questions, assignments = _attempt_content(
        attempt,
        request.POST if request.method == 'POST' else None,
    )
    error = None
    if request.method == 'POST' and attempt.status == 'started':
        problem_answers = {
            str(item['assignment'].id): (
                request.POST.get(f'assignment_{item["assignment"].id}', '').strip()
            )
            for item in assignments
        }
        if len(questions) != len(attempt.question_ids) or len(assignments) != len(attempt.assignment_ids):
            error = 'Imtihon savollaridan ayrimlari o‘chirilgan; o‘qituvchiga murojaat qiling.'
        elif any(not answer for answer in problem_answers.values()):
            error = 'Iltimos, 5 ta masalaning barchasiga javob yozing.'
        else:
            selected_answers = {}
            correct_count = 0
            for item in questions:
                question = item['question']
                submitted_options = request.POST.getlist(f'question_{question.id}')
                valid_options = {
                    str(option.id)
                    for option in item['options']
                }
                selected = sorted(set(submitted_options) & valid_options)
                correct = sorted(
                    str(option.id)
                    for option in item['options']
                    if option.is_correct
                )
                if selected == correct:
                    correct_count += 1
                selected_answers[str(question.id)] = selected

            attempt.answers = {
                'questions': selected_answers,
                'assignments': problem_answers,
            }
            attempt.correct_answers = correct_count
            attempt.percentage = correct_count * 100 / len(questions)
            attempt.status = 'submitted'
            attempt.submitted_at = timezone.now()
            attempt.save(update_fields=(
                'answers',
                'correct_answers',
                'percentage',
                'status',
                'submitted_at',
            ))
            messages.success(request, 'Imtihon javoblari topshirildi.')
            return redirect('course_exam_attempt', attempt.id)

    return render(
        request,
        'courses/exam_attempt.html',
        {
            'attempt': attempt,
            'exam': exam,
            'questions': questions,
            'assignments': assignments,
            'error': error,
        },
    )
