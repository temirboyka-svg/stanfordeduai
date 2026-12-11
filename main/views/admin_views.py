import zipfile
from django.views.decorators.http import require_POST

from .common import *
from django.contrib.auth.forms import SetPasswordForm
from main.permissions import superuser_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from main.telegram_utils import send_telegram_message_to_user
from main.services.student_export import build_students_workbook
from main.services.student_import import read_student_rows


def _student_filters(request):
    return {
        'id': request.GET.get('id', '').strip(),
        'first_name': request.GET.get('first_name', '').strip(),
        'last_name': request.GET.get('last_name', '').strip(),
        'username': request.GET.get('username', '').strip(),
        'email': request.GET.get('email', '').strip(),
        'class_name': request.GET.get('class_name', '').strip(),
        'club_memberships': request.GET.get('club_memberships', '').strip(),
    }


def _filtered_students(filters):
    students = UserProfile.objects.filter(
        role='student'
    ).select_related('user')

    if filters['id'].isdigit():
        students = students.filter(id=filters['id'])
    elif filters['id']:
        students = students.none()
    for field in ('first_name', 'last_name', 'username', 'email'):
        if filters[field]:
            students = students.filter(**{
                f'user__{field}__icontains': filters[field]
            })
    if filters['class_name']:
        students = students.filter(
            class_name__icontains=filters['class_name']
        )
    if filters['club_memberships']:
        students = students.filter(
            club_memberships__icontains=filters['club_memberships']
        )
    return students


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
def admin_penalties(request):
    from main.services.deadline_service import (
        recompute_student_assignment_penalties,
    )
    from main.services.discipline_service import (
        recompute_student_discipline_penalties,
    )

    students = User.objects.filter(
        userprofile__role='student',
        courseenrollment__status='approved',
    ).distinct().order_by('username')
    discipline_rows = []
    deadline_rows = []

    for student in students:
        discipline_rows.extend(
            {
                'student': student,
                'penalty': penalty,
            }
            for penalty in recompute_student_discipline_penalties(student)
        )
        deadline_rows.extend(
            {
                'student': student,
                'penalty': penalty,
            }
            for penalty in recompute_student_assignment_penalties(student)
        )

    return render(
        request,
        'admin_panel/penalties.html',
        {
            'discipline_rows': discipline_rows,
            'deadline_rows': deadline_rows,
            'discipline_penalty_total': sum(
                row['penalty'].penalty_points
                for row in discipline_rows
            ),
            'deadline_penalty_total': sum(
                row['penalty'].penalty_points
                for row in deadline_rows
            ),
            'teacher_penalty_rows': TeacherManualPenalty.objects.filter(
                status='approved',
            ).select_related(
                'student',
                'teacher',
                'approved_by',
            ),
            'teacher_penalty_total': sum(
                penalty.penalty_points
                for penalty in TeacherManualPenalty.objects.filter(
                    status='approved',
                )
            ),
            'pending_teacher_penalty_rows': TeacherManualPenalty.objects.filter(
                status='pending',
            ).select_related(
                'student',
                'teacher',
            ),
        },
    )


@superuser_required
def students_list(request):
    filters = _student_filters(request)
    return render(
        request,
        'admin_panel/students.html',
        {
            'students': _filtered_students(filters),
            'filters': filters,
        }
    )


@superuser_required
def students_export(request):
    filters = _student_filters(request)
    students = _filtered_students(filters)
    rows = [
        (
            student.id,
            student.user.first_name,
            student.user.last_name,
            student.user.username,
            student.user.email,
            student.class_name,
            student.club_memberships,
        )
        for student in students
    ]
    response = HttpResponse(
        build_students_workbook(rows),
        content_type='application/vnd.openxmlformats-officedocument.'
        'spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="talabalar.xlsx"'
    return response


@superuser_required
def student_add(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password')
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()

        if not username or not password or not first_name or not last_name:
            messages.error(
                request,
                'Ism, familiya, username va parolni to‘ldiring.'
            )
            return render(
                request,
                'admin_panel/student_add.html',
                {'form_data': request.POST},
            )

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name
                )

                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = 'student'
                profile.class_name = request.POST.get('class_name', '').strip()
                profile.club_memberships = request.POST.get(
                    'club_memberships', ''
                ).strip()
                if request.FILES.get('profile_image'):
                    profile.profile_image = request.FILES['profile_image']
                profile.save()
        except IntegrityError:
            messages.error(request, 'Bu username allaqachon band.')
            return render(
                request,
                'admin_panel/student_add.html',
                {'form_data': request.POST},
            )
        return redirect('students_list')

    return render(request, 'admin_panel/student_add.html')


@superuser_required
def student_edit(request, id):
    profile = get_object_or_404(UserProfile, id=id, role='student')

    if request.method == 'POST':
        user = profile.user
        user.first_name = request.POST.get('first_name', '').strip()
        user.last_name = request.POST.get('last_name', '').strip()
        user.username = request.POST.get('username', '').strip()
        user.email = request.POST.get('email', '').strip()
        profile.class_name = request.POST.get('class_name', '').strip()
        profile.club_memberships = request.POST.get(
            'club_memberships', ''
        ).strip()
        if request.FILES.get('profile_image'):
            profile.profile_image = request.FILES['profile_image']

        try:
            with transaction.atomic():
                user.save()
                profile.save()
        except IntegrityError:
            messages.error(request, 'Bu username allaqachon band.')
            return render(
                request,
                'admin_panel/student_edit.html',
                {'profile': profile}
            )

        return redirect('students_list')

    return render(
        request,
        'admin_panel/student_edit.html',
        {'profile': profile}
    )


@superuser_required
def student_profile(request, id):
    profile = get_object_or_404(
        UserProfile.objects.select_related('user'),
        id=id,
        role='student'
    )
    return render(
        request,
        'admin_panel/student_profile.html',
        {'profile': profile}
    )


@superuser_required
def student_password_reset(request, id):
    profile = get_object_or_404(
        UserProfile.objects.select_related('user'),
        id=id,
        role='student'
    )
    form = SetPasswordForm(
        profile.user,
        request.POST if request.method == 'POST' else None,
    )
    for field_name, label in (
        ('new_password1', 'Yangi parol'),
        ('new_password2', 'Yangi parolni tasdiqlang'),
    ):
        field = form.fields[field_name]
        field.label = label
        field.widget.attrs.update({
            'class': 'form-control',
            'autocomplete': 'new-password',
        })

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(
            request,
            f"{profile.user.get_full_name() or profile.user.username} "
            'talabaning paroli yangilandi.'
        )
        return redirect('students_list')

    return render(
        request,
        'admin_panel/student_password_reset.html',
        {'profile': profile, 'form': form}
    )


@superuser_required
def student_import(request):
    if request.method != 'POST':
        return redirect('students_list')

    upload = request.FILES.get('excel_file')
    if not upload:
        messages.error(request, 'Import qilish uchun .xlsx fayl tanlang.')
        return redirect('students_list')

    try:
        rows = read_student_rows(upload)
        if not rows:
            raise ValueError('Excel faylida import qilinadigan qator topilmadi.')

        usernames = [row['username'].casefold() for row in rows]
        if len(usernames) != len(set(usernames)):
            raise ValueError('Excel faylida takrorlangan username bor.')

        with transaction.atomic():
            for row in rows:
                username = row['username']
                if User.objects.filter(username__iexact=username).exists():
                    raise ValueError(
                        f"{row['row_number']}-qatordagi username "
                        f"'{username}' allaqachon mavjud."
                    )

                user = User.objects.create_user(
                    username=username,
                    email=row.get('email', ''),
                    first_name=row.get('first_name', ''),
                    last_name=row.get('last_name', ''),
                    password=row.get('password') or None,
                )
                if not row.get('password'):
                    user.set_unusable_password()
                    user.save(update_fields=['password'])
                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = 'student'
                profile.class_name = row.get('class_name', '')
                profile.club_memberships = row.get('club_memberships', '')
                profile.save()
    except (ValueError, zipfile.BadZipFile) as error:
        messages.error(request, str(error))
        return redirect('students_list')
    except IntegrityError:
        messages.error(
            request,
            'Import vaqtida username takrorlandi. Faylni tekshirib qayta urinib ko‘ring.'
        )
        return redirect('students_list')

    messages.success(request, f'{len(rows)} ta talaba import qilindi.')
    return redirect('students_list')


@superuser_required
def student_delete(request, id):
    profile = get_object_or_404(UserProfile, id=id, role='student')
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
    filters = {
        'search': request.GET.get('search', '').strip(),
        'role': request.GET.get('role', '').strip(),
        'class_name': request.GET.get('class_name', '').strip(),
    }

    if filters['search']:
        profiles = profiles.filter(
            Q(user__first_name__icontains=filters['search'])
            | Q(user__last_name__icontains=filters['search'])
            | Q(user__username__icontains=filters['search'])
            | Q(user__email__icontains=filters['search'])
        )
    if filters['role']:
        profiles = profiles.filter(role=filters['role'])
    if filters['class_name']:
        profiles = profiles.filter(
            class_name__icontains=filters['class_name']
        )

    return render(
        request,
        'admin_panel/users_list.html',
        {
            'profiles': profiles,
            'filters': filters,
            'role_options': UserProfile.ROLE_CHOICES,
            'class_names': UserProfile.objects.exclude(
                class_name=''
            ).values_list('class_name', flat=True).distinct().order_by('class_name'),
        }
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
@require_POST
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
@require_POST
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
