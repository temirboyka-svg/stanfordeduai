from .common import *
from django.db import transaction
from django.db.models import Sum
from django.urls import reverse
from django.views.decorators.http import require_POST
from urllib.parse import urlencode
from main.permissions import teacher_or_superuser_required, owns_course_or_superuser
from main.forms import TeacherCourseForm
from main.models import (
    TEACHER_MANUAL_PENALTY_REASON_OPTIONS,
    TEACHER_MANUAL_PENALTY_POINTS,
    TeacherManualPenalty,
    TeacherRecognitionReward,
)
from main.services.statistics_service import teacher_dashboard_statistics
from quiz.forms import AnswerOptionForm, QuestionForm, QuizForm
from quiz.services.question_service import QuestionService
from quiz.services.quiz_service import QuizService
from django.utils import timezone
from django.db.models import Q
from main.services.deadline_service import parse_assignment_datetime
from main.services.ranking_reward_service import (
    process_ranking_reward_campaign,
)


@teacher_or_superuser_required
def teacher_dashboard(request):
    context = teacher_dashboard_statistics(request.user)
    return render(request, "teacher_panel/dashboard.html", context)


@teacher_or_superuser_required
def teacher_questions(request):
    questions = LessonQuestion.objects.select_related(
        "user",
        "lesson",
        "lesson__course",
    ).annotate(
        answer_count=Count("answers")
    )

    if not request.user.is_superuser:
        questions = questions.filter(lesson__course__teacher=request.user)

    return render(
        request,
        "teacher_panel/student_questions.html",
        {"questions": questions.order_by("-created_at")},
    )


@teacher_or_superuser_required
def teacher_answer_question(request, id):
    question = get_object_or_404(
        LessonQuestion.objects.select_related(
            "user",
            "lesson",
            "lesson__course",
        ),
        id=id,
    )

    if not owns_course_or_superuser(request.user, question.lesson.course):
        return redirect("teacher_questions")

    error = None
    answer_text = ""
    if request.method == "POST":
        answer_text = (request.POST.get("answer") or "").strip()
        if not answer_text:
            error = "Javob matnini kiriting."
        else:
            with transaction.atomic():
                LessonAnswer.objects.create(
                    question=question,
                    mentor=request.user,
                    answer=answer_text,
                    attachment=request.FILES.get("attachment"),
                )
                question.status = "answered"
                question.save(update_fields=["status"])
            return redirect("teacher_questions")

    return render(
        request,
        "teacher_panel/answer_question.html",
        {
            "question": question,
            "answers": question.answers.select_related("mentor").order_by("created_at"),
            "answer_text": answer_text,
            "error": error,
        },
    )


@teacher_or_superuser_required
def teacher_courses(request):
    if request.user.is_superuser:
        courses = Course.objects.all()
    else:
        courses = Course.objects.filter(teacher=request.user)

    return render(
        request,
        'teacher_panel/courses.html',
        {'courses': courses}
    )


@teacher_or_superuser_required
def teacher_course_edit(request, id):
    course = get_object_or_404(Course, id=id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    form = TeacherCourseForm(
        request.POST if request.method == 'POST' else None,
        instance=course,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Kurs ma’lumotlari saqlandi.')
        return redirect('teacher_course_detail', course.id)

    return render(
        request,
        'teacher_panel/course_edit.html',
        {'course': course, 'form': form},
    )


@teacher_or_superuser_required
def teacher_course_detail(request, id):

    course = get_object_or_404(Course, id=id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    lessons = Lesson.objects.filter(course=course).order_by('order')
    campaigns = RankingRewardCampaign.objects.filter(
        course=course,
    ).select_related('teacher').prefetch_related('awards')
    for campaign in campaigns:
        process_ranking_reward_campaign(campaign)
    class_names = UserProfile.objects.filter(
        user__courseenrollment__course=course,
        user__courseenrollment__status='approved',
        class_name__isnull=False,
    ).exclude(
        class_name='',
    ).values_list(
        'class_name',
        flat=True,
    ).distinct().order_by('class_name')

    return render(
        request,
        'teacher_panel/course_detail.html',
        {
            'course': course,
            'lessons': lessons,
            'ranking_campaigns': campaigns,
            'reward_class_names': class_names,
        }
    )


@teacher_or_superuser_required
def start_ranking_reward_campaign(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    if request.method != 'POST':
        return redirect('teacher_course_detail', course.id)

    class_name = request.POST.get('target_class_name', '').strip()
    start_at = parse_assignment_datetime(request.POST.get('start_at'))
    end_at = parse_assignment_datetime(request.POST.get('end_at'))

    if not class_name:
        messages.error(request, "Rag‘bat uchun sinfni tanlang.")
        return redirect('teacher_course_detail', course.id)
    if not UserProfile.objects.filter(
        user__courseenrollment__course=course,
        user__courseenrollment__status='approved',
        class_name__iexact=class_name,
    ).exists():
        messages.error(request, "Tanlangan sinfda tasdiqlangan o‘quvchilar topilmadi.")
        return redirect('teacher_course_detail', course.id)
    if not start_at or not end_at:
        messages.error(request, "Boshlanish va tugash vaqtini to‘liq kiriting.")
        return redirect('teacher_course_detail', course.id)
    if end_at <= start_at:
        messages.error(request, "Tugash vaqti boshlanish vaqtidan keyin bo‘lishi kerak.")
        return redirect('teacher_course_detail', course.id)

    campaign = RankingRewardCampaign.objects.create(
        course=course,
        teacher=request.user,
        target_class_name=class_name,
        start_at=start_at,
        end_at=end_at,
        status='active' if timezone.now() >= start_at else 'scheduled',
    )
    messages.success(
        request,
        f"{class_name} sinfi uchun rag‘bat bosqichi boshlandi.",
    )
    return redirect('teacher_course_detail', course.id)


def _teacher_eligible_student_profiles(user):
    profiles = UserProfile.objects.filter(
        role='student',
        user__courseenrollment__status='approved',
    ).exclude(class_name='')
    if not user.is_superuser:
        profiles = profiles.filter(
            user__courseenrollment__course__teacher=user,
        )
    return profiles.distinct()


@teacher_or_superuser_required
def teacher_rewards(request):
    eligible_profiles = _teacher_eligible_student_profiles(request.user)
    class_names = list(
        eligible_profiles.values_list(
            'class_name',
            flat=True,
        ).distinct().order_by('class_name')
    )

    selected_class = request.POST.get(
        'class_name',
        request.GET.get('class_name', ''),
    ).strip()

    if request.method == 'POST':
        points = request.POST.get('reward_points')
        student_id = request.POST.get('student_id')
        profile = None
        if student_id and student_id.isdecimal():
            profile = eligible_profiles.filter(
                user_id=student_id,
                class_name__iexact=selected_class,
            ).first()
        if not profile:
            messages.error(
                request,
                'Tanlangan sinfdagi faol o‘quvchini tanlang.',
            )
        elif points not in {'1', '2'}:
            messages.error(request, 'Faqat 1 yoki 2 ball berish mumkin.')
        elif TeacherRecognitionReward.objects.filter(
            teacher=request.user,
            student=profile.user,
            status='pending',
        ).exists():
            messages.warning(
                request,
                'Bu o‘quvchi uchun avvalgi rag‘bat so‘rovi tasdiqlanishi kutilmoqda.',
            )
        else:
            TeacherRecognitionReward.objects.create(
                teacher=request.user,
                student=profile.user,
                class_name=profile.class_name,
                reward_points=int(points),
                reward_type='teacher_recognition',
                reason=(request.POST.get('reason') or '').strip(),
            )
            messages.success(
                request,
                'Rag‘bat so‘rovi yuborildi. Ball koordinator tasdiqlagach qo‘shiladi.',
            )
        return redirect(
            f'{reverse("teacher_rewards")}?'
            f'{urlencode({"class_name": selected_class})}'
        )

    selected_profile = None
    student_rows = []
    normalized_class = next(
        (
            name for name in class_names
            if name.casefold() == selected_class.casefold()
        ),
        None,
    )
    if normalized_class:
        selected_profile = normalized_class
        profiles = eligible_profiles.filter(
            class_name__iexact=normalized_class,
        ).select_related('user').order_by(
            'user__last_name',
            'user__first_name',
            'user__username',
        )
        recent_rewards = TeacherRecognitionReward.objects.filter(
            teacher=request.user,
            student__in=profiles.values('user_id'),
        ).select_related(
            'student',
            'approved_by',
        ).order_by('-created_at')
        latest_by_student = {}
        for reward in recent_rewards:
            latest_by_student.setdefault(reward.student_id, reward)
        student_rows = [
            {
                'profile': profile,
                'latest_reward': latest_by_student.get(profile.user_id),
            }
            for profile in profiles
        ]

    reward_history = TeacherRecognitionReward.objects.filter(
        teacher=request.user,
    ).select_related(
        'student',
        'approved_by',
    )[:100]
    return render(
        request,
        'teacher_panel/rewards.html',
        {
            'class_names': class_names,
            'selected_class': selected_profile,
            'student_rows': student_rows,
            'reward_history': reward_history,
        },
    )


@teacher_or_superuser_required
def teacher_penalties(request):
    eligible_profiles = _teacher_eligible_student_profiles(request.user)
    class_names = list(
        eligible_profiles.values_list(
            'class_name',
            flat=True,
        ).distinct().order_by('class_name')
    )
    selected_class = request.POST.get(
        'class_name',
        request.GET.get('class_name', ''),
    ).strip()

    if request.method == 'POST':
        student_id = request.POST.get('student_id')
        reason_code = request.POST.get('reason_code', '')
        profile = None
        if student_id and student_id.isdecimal():
            profile = eligible_profiles.filter(
                user_id=student_id,
                class_name__iexact=selected_class,
            ).first()
        penalty_points = TEACHER_MANUAL_PENALTY_POINTS.get(reason_code)
        if not profile:
            messages.error(
                request,
                'Tanlangan sinfdagi faol o‘quvchini tanlang.',
            )
        elif penalty_points is None:
            messages.error(request, 'Jarima sababini ro‘yxatdan tanlang.')
        else:
            TeacherManualPenalty.objects.create(
                teacher=request.user,
                student=profile.user,
                class_name=profile.class_name,
                reason_code=reason_code,
                penalty_points=penalty_points,
                details=(request.POST.get('details') or '').strip(),
            )
            messages.success(
                request,
                'Jarima so‘rovi yuborildi. U mentor tasdiqlagandan keyin hisobga olinadi.',
            )
        return redirect(
            f'{reverse("teacher_penalties")}?'
            f'{urlencode({"class_name": selected_class})}'
        )

    selected_profile = next(
        (
            name for name in class_names
            if name.casefold() == selected_class.casefold()
        ),
        None,
    )
    student_profiles = []
    if selected_profile:
        student_profiles = eligible_profiles.filter(
            class_name__iexact=selected_profile,
        ).select_related('user').order_by(
            'user__last_name',
            'user__first_name',
            'user__username',
        )

    penalty_history = TeacherManualPenalty.objects.filter(
        teacher=request.user,
    ).select_related(
        'student',
        'approved_by',
    )[:100]
    penalty_totals = TeacherManualPenalty.objects.filter(
        teacher=request.user,
        status='approved',
    ).aggregate(total=Sum('penalty_points'))
    pending_count = TeacherManualPenalty.objects.filter(
        teacher=request.user,
        status='pending',
    ).count()
    return render(
        request,
        'teacher_panel/penalties.html',
        {
            'class_names': class_names,
            'selected_class': selected_profile,
            'student_profiles': student_profiles,
            'penalty_options': TEACHER_MANUAL_PENALTY_REASON_OPTIONS,
            'penalty_history': penalty_history,
            'approved_penalty_total': penalty_totals['total'] or 0,
            'pending_penalty_count': pending_count,
        },
    )


@teacher_or_superuser_required
def teacher_lesson_add(request, course_id):

    course = get_object_or_404(Course, id=course_id)
    if not owns_course_or_superuser(request.user, course):
        return redirect('/')

    if request.method == 'POST':
        Lesson.objects.create(
            course=course,
            title=request.POST.get('title'),
            content=request.POST.get('content'),
            qr_image=request.POST.get('qr_image'),
            order=request.POST.get('order') or 1
        )
        return redirect('teacher_course_detail', course.id)

    return render(
        request,
        'teacher_panel/lesson_add.html',
        {'course': course}
    )


@teacher_or_superuser_required
def teacher_lesson_edit(request, id):

    lesson = get_object_or_404(Lesson, id=id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    if request.method == 'POST':
        lesson.title = request.POST.get('title')
        lesson.content = request.POST.get('content')
        lesson.qr_image = request.POST.get('qr_image')
        lesson.order = request.POST.get('order') or lesson.order
        lesson.save()

        return redirect('teacher_course_detail', lesson.course.id)

    return render(
        request,
        'teacher_panel/lesson_edit.html',
        {'lesson': lesson}
    )


@teacher_or_superuser_required
def teacher_lesson_delete(request, id):

    lesson = get_object_or_404(Lesson, id=id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    course_id = lesson.course.id
    lesson.delete()

    return redirect('teacher_course_detail', course_id)


@teacher_or_superuser_required
def teacher_lesson_quizzes(request, id):

    lesson = get_object_or_404(Lesson, id=id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    quizzes = Quiz.objects.filter(lesson=lesson).prefetch_related("questions")

    return render(
        request,
        "teacher_panel/quiz_list.html",
        {
            "lesson": lesson,
            "quizzes": quizzes,
            "total_questions": Question.objects.filter(
                quiz__lesson=lesson
            ).count(),
            "active_quizzes": quizzes.filter(is_active=True).count(),
        }
    )



@teacher_or_superuser_required
def teacher_enrollments(request):

    enrollments = CourseEnrollment.objects.filter(
        course__teacher=request.user,
        status='pending'
    ).select_related('student', 'course')

    return render(
        request,
        'teacher_panel/enrollments.html',
        {'enrollments': enrollments}
    )


@teacher_or_superuser_required
@require_POST
def approve_enrollment(request, id):

    enrollment = get_object_or_404(CourseEnrollment, id=id)
    if not owns_course_or_superuser(request.user, enrollment.course):
        return redirect('/')

    enrollment.status = 'approved'
    enrollment.save()

    return redirect('teacher_enrollments')


@teacher_or_superuser_required
@require_POST
def reject_enrollment(request, id):

    enrollment = get_object_or_404(CourseEnrollment, id=id)
    if not owns_course_or_superuser(request.user, enrollment.course):
        return redirect('/')

    enrollment.status = 'rejected'
    enrollment.save()

    return redirect('teacher_enrollments')


@teacher_or_superuser_required
def teacher_students(request):
    enrollments = CourseEnrollment.objects.filter(
        status='approved',
    )
    if not request.user.is_superuser:
        enrollments = enrollments.filter(course__teacher=request.user)

    enrollments = enrollments.select_related(
        'student',
        'student__userprofile',
        'course',
    ).order_by(
        'student__first_name',
        'student__last_name',
        'course__title',
    )
    filters = {
        'class_name': request.GET.get('class_name', '').strip(),
        'course_id': request.GET.get('course_id', '').strip(),
        'club_memberships': request.GET.get('club_memberships', '').strip(),
    }

    if filters['class_name']:
        enrollments = enrollments.filter(
            student__userprofile__class_name=filters['class_name']
        )
    if filters['course_id']:
        if filters['course_id'].isdigit():
            enrollments = enrollments.filter(
                course_id=filters['course_id']
            )
        else:
            enrollments = enrollments.none()
    if filters['club_memberships']:
        enrollments = enrollments.filter(
            student__userprofile__club_memberships__icontains=filters['club_memberships']
        )

    teacher_enrollments = CourseEnrollment.objects.filter(status='approved')
    if not request.user.is_superuser:
        teacher_enrollments = teacher_enrollments.filter(
            course__teacher=request.user
        )
    class_names = UserProfile.objects.filter(
        user_id__in=teacher_enrollments.values('student_id'),
    ).exclude(
        class_name=''
    ).values_list(
        'class_name',
        flat=True,
    ).distinct().order_by('class_name')
    courses = Course.objects.all()
    if not request.user.is_superuser:
        courses = courses.filter(teacher=request.user)
    courses = courses.order_by('title')

    return render(
        request,
        'teacher_panel/students.html',
        {
            'enrollments': enrollments,
            'filters': filters,
            'class_names': class_names,
            'courses': courses,
        }
    )


@teacher_or_superuser_required
@require_POST
def teacher_transfer_student(request, enrollment_id):
    enrollment = get_object_or_404(
        CourseEnrollment.objects.select_related('course', 'student'),
        id=enrollment_id,
        status='approved',
    )
    if not owns_course_or_superuser(request.user, enrollment.course):
        return redirect('teacher_students')

    target_course_id = request.POST.get('target_course_id', '').strip()
    if not target_course_id.isdigit():
        messages.error(request, "Ko‘chiriladigan kursni tanlang.")
        return redirect('teacher_students')

    target_courses = Course.objects.all()
    if not request.user.is_superuser:
        target_courses = target_courses.filter(teacher=request.user)
    target_course = get_object_or_404(target_courses, id=target_course_id)

    if target_course.id == enrollment.course_id:
        messages.error(request, "O‘quvchi hozirning o‘zida shu kursda.")
        return redirect('teacher_students')

    if CourseEnrollment.objects.filter(
        student=enrollment.student,
        course=target_course,
    ).exists():
        messages.error(
            request,
            "O‘quvchi tanlangan kursga allaqachon yozilgan; ko‘chirish bajarilmadi.",
        )
        return redirect('teacher_students')

    enrollment.course = target_course
    enrollment.save(update_fields=['course'])
    messages.success(
        request,
        f"O‘quvchi {target_course.title} kursiga ko‘chirildi.",
    )
    return redirect('teacher_students')


@teacher_or_superuser_required
@require_POST
def teacher_remove_student_from_course(request, enrollment_id):
    enrollment = get_object_or_404(
        CourseEnrollment.objects.select_related('course'),
        id=enrollment_id,
        status='approved',
    )
    if not owns_course_or_superuser(request.user, enrollment.course):
        return redirect('teacher_students')

    enrollment.delete()
    messages.success(
        request,
        "O‘quvchi tanlangan kursdan o‘chirildi.",
    )
    return redirect('teacher_students')


@teacher_or_superuser_required
def teacher_quizzes(request, lesson_id):

    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    quizzes = Quiz.objects.filter(
        lesson=lesson
    ).prefetch_related("questions")

    return render(
        request,
        "teacher_panel/quiz_list.html",
        {
            "lesson": lesson,
            "quizzes": quizzes,
            "total_questions": Question.objects.filter(
                quiz__lesson=lesson
            ).count(),
            "active_quizzes": quizzes.filter(is_active=True).count(),
        }
    )


@teacher_or_superuser_required
def teacher_quiz_add(request, lesson_id):

    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not owns_course_or_superuser(request.user, lesson.course):
        return redirect('/')

    form = QuizForm(
        request.POST if request.method == "POST" else None,
        lesson=lesson,
        user=request.user,
        select_location=True,
    )

    if request.method == "POST" and form.is_valid():
        quiz = QuizService.create(form)
        messages.success(request, "Quiz muvaffaqiyatli yaratildi.")
        return redirect("teacher_quizzes", quiz.lesson_id)

    return render(
        request,
        "teacher_panel/quiz_add.html",
        {"lesson": lesson, "form": form}
    )


@teacher_or_superuser_required
def teacher_quiz_edit(request, quiz_id):

    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect('/')

    form = QuizForm(
        request.POST if request.method == "POST" else None,
        instance=quiz,
        lesson=quiz.lesson,
    )

    if request.method == "POST" and form.is_valid():
        QuizService.update(form)
        messages.success(request, "Quiz muvaffaqiyatli yangilandi.")
        return redirect("teacher_quizzes", quiz.lesson.id)

    return render(
        request,
        "teacher_panel/quiz_add.html",
        {
            "quiz": quiz,
            "lesson": quiz.lesson,
            "form": form,
        }
    )


@teacher_or_superuser_required
def teacher_quiz_delete(request, quiz_id):

    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect('/')

    lesson_id = quiz.lesson.id
    quiz.delete()

    return redirect("teacher_quizzes", lesson_id)


@teacher_or_superuser_required
def teacher_quiz_questions(request, quiz_id):

    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect('/')

    questions = Question.objects.filter(
        quiz=quiz
    ).prefetch_related("options").order_by("order")

    return render(
        request,
        "teacher_panel/questions.html",
        {
            "quiz": quiz,
            "questions": questions,
            "question_count": questions.count(),
        }
    )


@teacher_or_superuser_required
def teacher_question_add(request, quiz_id):

    quiz = get_object_or_404(Quiz, id=quiz_id)
    if not owns_course_or_superuser(request.user, quiz.lesson.course):
        return redirect('/')

    form = QuestionForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    option_texts = (
        request.POST.getlist("option_text")
        if request.method == "POST"
        else ["", ""]
    )
    correct_options = set(
        request.POST.getlist("correct_options")
        if request.method == "POST"
        else []
    )
    correct_option = request.POST.get("correct_option") if request.method == "POST" else None
    selected_options = correct_options or ({correct_option} if correct_option is not None else set())
    option_rows = [
        {
            "text": text,
            "index": index,
            "is_correct": str(index) in selected_options,
        }
        for index, text in enumerate(option_texts)
    ]
    while len(option_rows) < 2:
        option_rows.append(
            {
                "text": "",
                "index": len(option_rows),
                "is_correct": False,
            }
        )

    if request.method == "POST" and form.is_valid():
        question_type = form.cleaned_data["question_type"]
        choice_types = {"single", "multiple", "true_false"}
        valid_options = [
            (index, text.strip())
            for index, text in enumerate(option_texts)
            if text.strip()
        ]
        if question_type not in choice_types:
            valid_options = []
            selected_options = set()

        correct_count = sum(
            str(index) in selected_options
            for index, _ in valid_options
        )

        if question_type in choice_types and len(valid_options) < 2:
            form.add_error(None, "Tanlovli savol uchun kamida 2 ta javob varianti kiriting.")
        elif question_type == "true_false" and len(valid_options) != 2:
            form.add_error(None, "To'g'ri / Noto'g'ri savolida aynan 2 ta variant bo'lishi kerak.")
        elif question_type in {"single", "true_false"} and correct_count != 1:
            form.add_error(None, "Bitta to'g'ri javobni belgilang.")
        elif question_type == "multiple" and correct_count < 1:
            form.add_error(None, "Kamida bitta to'g'ri javobni belgilang.")

        if form.is_valid():
            with transaction.atomic():
                question = QuestionService.create(form, quiz)
                for order, (index, text) in enumerate(valid_options, start=1):
                    AnswerOption.objects.create(
                        question=question,
                        text=text,
                        is_correct=str(index) in selected_options,
                        order=order,
                    )

            messages.success(request, "Savol muvaffaqiyatli yaratildi.")
            return redirect("teacher_quiz_questions", quiz.id)

    return render(
        request,
        "teacher_panel/question_add.html",
        {
            "quiz": quiz,
            "form": form,
            "option_rows": option_rows,
            "selected_question_type": form["question_type"].value() or "single",
        }
    )


@teacher_or_superuser_required
def teacher_question_edit(request, id):

    question = get_object_or_404(Question, id=id)
    if not owns_course_or_superuser(request.user, question.quiz.lesson.course):
        return redirect('/')

    form = QuestionForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=question,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Savol yangilandi.")
        return redirect("teacher_quiz_questions", question.quiz.id)

    return render(
        request,
        "teacher_panel/question_edit.html",
        {"question": question, "form": form},
    )


@teacher_or_superuser_required
def teacher_question_delete(request, id):

    question = get_object_or_404(Question, id=id)
    if not owns_course_or_superuser(request.user, question.quiz.lesson.course):
        return redirect('/')

    quiz_id = question.quiz.id
    if request.method != "POST":
        return redirect("teacher_quiz_questions", quiz_id)

    question.delete()
    messages.success(request, "Savol o‘chirildi.")

    return redirect("teacher_quiz_questions", quiz_id)


@teacher_or_superuser_required
def teacher_question_options(request, question_id):

    question = get_object_or_404(Question, id=question_id)
    if not owns_course_or_superuser(request.user, question.quiz.lesson.course):
        return redirect('/')

    options = AnswerOption.objects.filter(question=question).order_by("order")

    return render(
        request,
        "teacher_panel/options.html",
        {
            "question": question,
            "options": options,
            "quiz": question.quiz,
        }
    )


@teacher_or_superuser_required
def teacher_option_add(request, question_id):

    question = get_object_or_404(Question, id=question_id)
    if not owns_course_or_superuser(request.user, question.quiz.lesson.course):
        return redirect('/')

    form = AnswerOptionForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        option = form.save(commit=False)
        option.question = question
        option.order = question.options.count() + 1
        option.save()
        messages.success(request, "Javob varianti qo'shildi.")
        return redirect("teacher_question_options", question.id)

    return render(
        request,
        "teacher_panel/option_add.html",
        {"question": question, "form": form}
    )


@teacher_or_superuser_required
def teacher_option_edit(request, id):

    option = get_object_or_404(AnswerOption, id=id)
    if not owns_course_or_superuser(request.user, option.question.quiz.lesson.course):
        return redirect('/')

    if request.method == "POST":
        option.text = request.POST.get("text")
        option.is_correct = (request.POST.get("is_correct") == "on")
        option.order = request.POST.get("order", 1) or option.order

        if request.FILES.get("image"):
            option.image = request.FILES.get("image")

        option.save()
        return redirect("teacher_question_options", option.question.id)

    return render(
        request,
        "teacher_panel/option_edit.html",
        {"option": option}
    )


@teacher_or_superuser_required
def teacher_option_delete(request, id):

    option = get_object_or_404(AnswerOption, id=id)
    if not owns_course_or_superuser(request.user, option.question.quiz.lesson.course):
        return redirect('/')

    question_id = option.question.id
    option.delete()

    return redirect("teacher_question_options", question_id)
