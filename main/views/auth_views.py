from .common import *
from main.permissions import superuser_required







def register_view(request):

    error = ""

    if request.method == 'POST':

        username = request.POST['username']

        email = request.POST['email']

        first_name = request.POST['first_name']

        last_name = request.POST['last_name']

        password = request.POST['password']

        if User.objects.filter(username=username).exists():

            error = "Bu username allaqachon mavjud"

        else:

            User.objects.create_user(

                username=username,

                email=email,

                first_name=first_name,

                last_name=last_name,

                password=password

            )

            return redirect('/login/')

    return render(request, 'auth/register.html', {

        'error': error

    })



def login_view(request):

    def role_dashboard(user):
        profile, _ = UserProfile.objects.get_or_create(user=user)

        if user.is_superuser or profile.role == 'admin':
            return 'admin_dashboard'
        if profile.role == 'teacher':
            return 'teacher_dashboard'
        if profile.role == 'mentor':
            return 'mentor_dashboard'
        if profile.role == 'student':
            return 'student_dashboard'
        return 'home'

    if request.user.is_authenticated:
        return redirect(role_dashboard(request.user))

    error = ""

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()

        password = request.POST.get('password', '')

        user = authenticate(

            request,

            username=username,

            password=password

        )

        if user is not None:

            login(request, user)

            return redirect(role_dashboard(user))

        error = "Foydalanuvchi nomi yoki parol noto'g'ri"

    return render(request, 'auth/login.html', {'error': error})



def logout_view(request):

    logout(request)

    return redirect('/')


@login_required
def profile_view(request):

    results = Result.objects.filter(
        user=request.user
    ).order_by('-created_at')
    project_submissions = CourseProjectSubmission.objects.filter(
        student=request.user,
    ).select_related(
        'project',
        'project__course',
    ).order_by('-submitted_at')[:10]

    profile, _ = UserProfile.objects.get_or_create(
        user=request.user
    )

    student_lessons = Lesson.objects.filter(
        course__courseenrollment__student=request.user,
        course__courseenrollment__status='approved',
    ).distinct()
    total_lessons = student_lessons.count()
    completed_lessons = LessonProgress.objects.filter(
        user=request.user,
        completed=True,
        lesson__in=student_lessons,
    ).values(
        'lesson_id'
    ).distinct().count()
    tests_count = results.count()
    total_score = sum(r.score for r in results)
    certificates_count = Certificate.objects.filter(
        user=request.user
    ).count()
    progress = (
        min(100, int(completed_lessons * 100 / total_lessons))
        if total_lessons
        else 0
    )

    return render(
        request,
        'auth/profile.html',
        {
            'results': results,
            'project_submissions': project_submissions,
            'profile': profile,
            'completed_lessons': completed_lessons,
            'tests_count': tests_count,
            'total_score': total_score,
            'certificates_count': certificates_count,
            'progress': progress,
        }
    )


@superuser_required
def profile_edit(request):

    profile, created = UserProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':

        request.user.first_name = request.POST.get(
            'first_name'
        )

        request.user.last_name = request.POST.get(
            'last_name'
        )

        request.user.email = request.POST.get(
            'email'
        )

        request.user.save()

        profile.telegram_chat_id = request.POST.get(
            'telegram_chat_id'
        )

        profile.telegram_token = request.POST.get(
            'telegram_token'
        )
        profile.dark_mode = request.POST.get('dark_mode') == 'on'

        if request.FILES.get('profile_image'):
            profile.profile_image = request.FILES.get(
                'profile_image'
            )

        profile.save()

        old_password = request.POST.get('old_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')
        if old_password or new_password or confirm_password:
            if not request.user.check_password(old_password):
                messages.error(request, "Eski parol noto'g'ri")
            elif new_password != confirm_password:
                messages.error(request, "Yangi parollar mos emas")
            elif not new_password:
                messages.error(request, "Yangi parol bo'sh bo'lishi mumkin emas")
            else:
                request.user.set_password(new_password)
                request.user.save()
                update_session_auth_hash(request, request.user)
                messages.success(request, "Parol muvaffaqiyatli o'zgartirildi")

        messages.success(
            request,
            "Sozlamalar saqlandi"
        )

        return redirect(
            'profile_edit'
        )

    return render(

        request,

        'admin_panel/profile_edit.html',

        {

            'profile': profile

        }

    )



@superuser_required
def change_password(request):

    if request.method == 'POST':

        old_password = request.POST.get(
            'old_password'
        )

        new_password = request.POST.get(
            'new_password'
        )

        confirm_password = request.POST.get(
            'confirm_password'
        )

        if not request.user.check_password(
            old_password
        ):

            messages.error(
                request,
                "Eski parol noto'g'ri"
            )

            return redirect(
                'change_password'
            )

        if new_password != confirm_password:

            messages.error(
                request,
                "Yangi parollar mos emas"
            )

            return redirect(
                'change_password'
            )

        request.user.set_password(
            new_password
        )

        request.user.save()

        update_session_auth_hash(
            request,
            request.user
        )

        messages.success(
            request,
            "Parol muvaffaqiyatli o'zgartirildi"
        )

        return redirect(
            'change_password'
        )

    return render(

        request,

        'admin_panel/change_password.html'

    )



@login_required
def user_profile_edit(request):

    profile, created = UserProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':

        request.user.first_name = request.POST.get('first_name')
        request.user.last_name = request.POST.get('last_name')
        request.user.email = request.POST.get('email')

        request.user.save()

        role = 'admin' if request.user.is_superuser else profile.role

        if role != 'student' and request.FILES.get('profile_image'):
            profile.profile_image = request.FILES.get(
                'profile_image'
            )

        profile.telegram_chat_id = request.POST.get(
            'telegram_chat_id',
            profile.telegram_chat_id or '',
        )
        profile.telegram_token = request.POST.get(
            'telegram_token',
            profile.telegram_token or '',
        )
        profile.dark_mode = request.POST.get('dark_mode') == 'on'

        if role == 'student':
            profile.class_name = request.POST.get(
                'class_name',
                profile.class_name or '',
            )
            profile.club_memberships = request.POST.get(
                'club_memberships',
                profile.club_memberships or '',
            )

        profile.save()

        old_password = request.POST.get('old_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')
        if old_password or new_password or confirm_password:
            if not request.user.check_password(old_password):
                messages.error(request, "Eski parol noto'g'ri")
            elif new_password != confirm_password:
                messages.error(request, "Yangi parollar mos emas")
            elif not new_password:
                messages.error(request, "Yangi parol bo'sh bo'lishi mumkin emas")
            else:
                request.user.set_password(new_password)
                request.user.save()
                update_session_auth_hash(request, request.user)
                messages.success(request, "Parol muvaffaqiyatli o'zgartirildi")

        return redirect('user_profile_edit')

    role = 'admin' if request.user.is_superuser else profile.role

    if role == 'teacher':

        template = 'teacher_panel/profile_edit.html'

    elif role == 'mentor':

        template = 'mentor_panel/profile_edit.html'

    elif role == 'admin':

        template = 'admin_panel/profile_edit.html'

    else:

        template = 'student_panel/profile_edit.html'

    return render(
        request,
        template,
        {
            'profile': profile
        }
    )