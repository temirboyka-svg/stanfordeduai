from .common import *
from main.permissions import superuser_required
from django.db import IntegrityError, transaction
from main.telegram_utils import send_telegram_message_to_user


@superuser_required
def admin_dashboard(request):
    context = {
        'students_count':
            UserProfile.objects.filter(role='student').count(),
        'courses_count':
            Course.objects.count(),
        'lessons_count':
            Lesson.objects.count(),
        'assignments_count':
            Assignment.objects.count(),
        'questions_count':
            LessonQuestion.objects.count(),
        'pending_questions':
            LessonQuestion.objects.filter(
                status='pending'
            ).count(),
        'quiz_count': Quiz.objects.count(),
        'quiz_questions': Question.objects.count(),
        'quiz_attempts': QuizAttempt.objects.count(),
    }

    return render(
        request,
        'admin_panel/dashboard.html',
        context
    )


@superuser_required
def students_list(request):
    students = UserProfile.objects.filter(
        role='student'
    ).select_related('user')

    return render(
        request,
        'admin_panel/students.html',
        {'students': students}
    )


@superuser_required
def student_add(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )

        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = 'student'
        profile.save()

        return redirect('students_list')

    return render(request, 'admin_panel/student_add.html')


@superuser_required
def student_edit(request, id):
    profile = UserProfile.objects.get(id=id)

    if request.method == 'POST':
        profile.user.first_name = request.POST.get('first_name')
        profile.user.last_name = request.POST.get('last_name')
        profile.user.username = request.POST.get('username')
        profile.user.email = request.POST.get('email')
        profile.user.save()

        return redirect('students_list')

    return render(
        request,
        'admin_panel/student_edit.html',
        {'profile': profile}
    )


@superuser_required
def student_delete(request, id):
    profile = UserProfile.objects.get(id=id)
    profile.user.delete()
    return redirect('students_list')


@superuser_required
def mentors_list(request):
    mentors = UserProfile.objects.filter(
        role='mentor'
    ).select_related('user')

    return render(
        request,
        'admin_panel/mentors.html',
        {'mentors': mentors}
    )


@superuser_required
def mentor_add(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        form_data = {
            'username': username,
            'first_name': first_name,
            'last_name': last_name,
            'email': email,
        }

        if not username or not password:
            return render(
                request,
                'admin_panel/mentor_add.html',
                {
                    **form_data,
                    'error': 'Username va parol majburiy maydonlar.'
                }
            )

        if User.objects.filter(username__iexact=username).exists():
            return render(
                request,
                'admin_panel/mentor_add.html',
                {
                    **form_data,
                    'error': 'Bu username allaqachon band.'
                }
            )

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    password=password
                )

                profile = UserProfile.objects.get_or_create(user=user)[0]
                profile.role = 'mentor'
                profile.save()
        except IntegrityError:
            return render(
                request,
                'admin_panel/mentor_add.html',
                {
                    **form_data,
                    'error': 'Bu username allaqachon band.'
                }
            )

        return redirect('mentors_list')

    return render(request, 'admin_panel/mentor_add.html')


@superuser_required
def mentor_edit(request, id):
    profile = UserProfile.objects.get(id=id)

    if request.method == 'POST':
        profile.user.username = request.POST.get('username')
        profile.user.first_name = request.POST.get('first_name')
        profile.user.last_name = request.POST.get('last_name')
        profile.user.email = request.POST.get('email')
        profile.user.save()

        return redirect('mentors_list')

    return render(
        request,
        'admin_panel/mentor_edit.html',
        {'profile': profile}
    )


@superuser_required
def mentor_delete(request, id):
    profile = UserProfile.objects.get(id=id)
    profile.user.delete()
    return redirect('mentors_list')


@superuser_required
def users_list(request):
    profiles = UserProfile.objects.select_related('user')

    return render(
        request,
        'admin_panel/users_list.html',
        {'profiles': profiles}
    )


@superuser_required
def user_role_edit(request, id):
    profile = get_object_or_404(UserProfile, id=id)

    if request.method == 'POST':
        profile.role = request.POST.get('role')
        profile.save()
        return redirect('users_list')

    return render(
        request,
        'admin_panel/user_role_edit.html',
        {'profile': profile}
    )


@superuser_required
def settings_view(request):
    profile = UserProfile.objects.filter(
        user=request.user
    ).first()

    return render(
        request,
        'admin_panel/settings.html',
        {'profile': profile}
    )


@superuser_required
def questions_list(request):
    questions = LessonQuestion.objects.select_related(
        'user', 'lesson', 'lesson__course'
    ).order_by('-created_at')

    return render(
        request,
        'admin_panel/questions.html',
        {
            'questions': questions,
            'pending_count': LessonQuestion.objects.filter(status='pending').count(),
            'answered_count': LessonQuestion.objects.filter(status='answered').count(),
            'closed_count': LessonQuestion.objects.filter(status='closed').count(),
        }
    )


@login_required
def toggle_theme(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    profile.dark_mode = not profile.dark_mode
    profile.save()
    return redirect(request.META.get('HTTP_REFERER', '/'))


@superuser_required
def admin_course_requests(request):
    enrollments = CourseEnrollment.objects.select_related(
        'student', 'course'
    ).order_by('-id')

    return render(
        request,
        'admin_panel/course_requests.html',
        {'enrollments': enrollments}
    )


@superuser_required
def admin_enrollment_approve(request, id):
    enrollment = get_object_or_404(CourseEnrollment, id=id)
    enrollment.status = 'approved'
    enrollment.save()

    profile = UserProfile.objects.filter(user=enrollment.student).first()
    if profile and profile.telegram_chat_id:
        send_telegram_message_to_user(
            profile.telegram_chat_id,
            f"🎉 Stanford EduAI\n\n📚 Kurs: {enrollment.course.title}\n\n"
            f"✅ Sizning kursga yozilish so'rovingiz tasdiqlandi.\n\n"
            f"🚀 Endi kursni boshlashingiz mumkin."
        )

    return redirect('admin_course_requests')


@superuser_required
def admin_enrollment_reject(request, id):
    enrollment = get_object_or_404(CourseEnrollment, id=id)
    enrollment.status = 'rejected'
    enrollment.save()

    profile = UserProfile.objects.filter(user=enrollment.student).first()
    if profile and profile.telegram_chat_id:
        send_telegram_message_to_user(
            profile.telegram_chat_id,
            f"❌ Stanford EduAI\n\n📚 Kurs: {enrollment.course.title}\n\n"
            f"Kursga yozilish so'rovingiz rad etildi."
        )

    return redirect('admin_course_requests')
