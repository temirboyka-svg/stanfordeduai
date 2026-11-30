from functools import wraps
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from main.models import CourseEnrollment


# --- Role check helpers ---

def is_student(user):
    return (
        hasattr(user, "userprofile")
        and user.userprofile.role == "student"
    )


def is_mentor(user):
    return (
        hasattr(user, "userprofile")
        and user.userprofile.role == "mentor"
    )


def is_teacher(user):
    return (
        hasattr(user, "userprofile")
        and user.userprofile.role == "teacher"
    )


def is_admin(user):
    return (
        hasattr(user, "userprofile")
        and user.userprofile.role == "admin"
    )


def can_access_course(user, course, enrollment=None):
    if (
        user.is_superuser
        or course.teacher_id == user.id
        or is_admin(user)
        or is_mentor(user)
    ):
        return True

    if enrollment is not None:
        return enrollment.status == 'approved'

    return CourseEnrollment.objects.filter(
        student=user,
        course=course,
        status='approved',
    ).exists()


# --- Role decorators ---

def superuser_required(view_func):
    """Faqat superuser (admin) uchun."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def mentor_required(view_func):
    """Faqat mentor roli uchun."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_mentor(request.user):
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def teacher_required(view_func):
    """Faqat teacher roli uchun."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_teacher(request.user):
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def student_required(view_func):
    """Faqat student roli uchun."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_student(request.user):
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def mentor_or_superuser_required(view_func):
    """Mentor yoki superuser uchun."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not (is_mentor(request.user) or request.user.is_superuser):
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def teacher_or_superuser_required(view_func):
    """Teacher yoki superuser uchun."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not (is_teacher(request.user) or request.user.is_superuser):
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def owns_course_or_superuser(user, course):
    """Kurs o'qituvchisi yoki superuser ekanligini tekshiradi."""
    return user.is_superuser or (course is not None and course.teacher_id == user.id)
