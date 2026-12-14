from .common import *
from main.permissions import can_access_course, superuser_required
from main.services.certificate_service import get_course_certificate_status
from main.services.lesson_progression import get_unlocked_lesson_ids
from main.models import (
    CourseExam,
    CourseExamClassPermission,
    CourseProject,
    CourseProjectClassPermission,
)
from main.constants import LESSONS_PER_COURSE_GROUP
from django.views.decorators.http import require_POST


def courses(request):

    courses = Course.objects.all()

    return render(
        request,
        'courses/courses.html',
        {
            'courses': courses
        }
    )




@login_required
def course_detail(request, course_id):


    course = get_object_or_404(
        Course,
        id=course_id
    )

    lessons = Lesson.objects.filter(
        course=course
    ).order_by('order', 'id')

    enrollment = CourseEnrollment.objects.filter(
        student=request.user,
        course=course
    ).first()
    is_course_teacher = (
        request.user.is_superuser
        or course.teacher_id == request.user.id
    )
    can_open_lessons = can_access_course(
        request.user,
        course,
        enrollment,
    )
    certificate_status = get_course_certificate_status(
        request.user,
        course,
    )
    unlocked_lesson_ids = (
        get_unlocked_lesson_ids(request.user, lessons)
        if can_open_lessons
        else set()
    )
    lesson_list = list(lessons)
    class_name = getattr(
        getattr(request.user, 'userprofile', None),
        'class_name',
        '',
    ).strip()
    course_exam_groups = []
    for offset in range(0, len(lesson_list), LESSONS_PER_COURSE_GROUP):
        group_number = offset // LESSONS_PER_COURSE_GROUP + 1
        group_lessons = lesson_list[
            offset:offset + LESSONS_PER_COURSE_GROUP
        ]
        exam = CourseExam.objects.filter(
            course=course,
            group_number=group_number,
        ).first()
        project = CourseProject.objects.filter(
            course=course,
            group_number=group_number,
            is_active=True,
        ).defer('solution').first()
        can_start_exam = bool(
            enrollment
            and enrollment.status == 'approved'
            and class_name
            and exam
            and exam.is_active
            and CourseExamClassPermission.objects.filter(
                exam=exam,
                class_name__iexact=class_name,
            ).exists()
        )
        can_open_project = bool(
            enrollment
            and enrollment.status == 'approved'
            and class_name
            and project
            and CourseProjectClassPermission.objects.filter(
                project=project,
                class_name__iexact=class_name,
            ).exists()
        )
        course_exam_groups.append({
            'lessons': group_lessons,
            'exam': exam,
            'project': project,
            'can_start_exam': can_start_exam,
            'can_open_project': can_open_project,
            'is_complete': (
                len(group_lessons) == LESSONS_PER_COURSE_GROUP
            ),
        })

    return render(
        request,
        'courses/course_detail.html',
        {
            'course': course,
            'lessons': lessons,
            'enrollment': enrollment,
            'is_course_teacher': is_course_teacher,
            'can_open_lessons': can_open_lessons,
            'unlocked_lesson_ids': unlocked_lesson_ids,
            'certificate_status': certificate_status,
            'course_exam_groups': course_exam_groups,
        }
    )






@superuser_required
def courses_list(request):

    courses = Course.objects.all()

    return render(
        request,
        'admin_panel/courses.html',
        {
            'courses': courses
        }
    )




@superuser_required
def course_add(request):


    teachers = User.objects.filter(
        userprofile__role='teacher'
    )

    if request.method == 'POST':

        teacher_id = request.POST.get(
            'teacher'
        )

        teacher = None

        if teacher_id:
            teacher = User.objects.get(
                id=teacher_id
            )

        Course.objects.create(

            title=request.POST.get(
                'title'
            ),

            description=request.POST.get(
                'description'
            ),

            image=request.FILES.get(
                'image'
            ),

            teacher=teacher,

            show_blockly = (
                    'show_blockly' in request.POST
            ),

            show_html_compiler = (
                    'show_html_compiler' in request.POST
            ),

            show_compiler = (
                    'show_compiler' in request.POST
            ),

            show_cpp_compiler = (
                    'show_cpp_compiler' in request.POST
            ),

            show_java_compiler = (
                    'show_java_compiler' in request.POST
            ),

            )

        return redirect(
            'courses_list'
        )

    return render(

        request,

        'admin_panel/course_add.html',

        {

            'teachers': teachers


        }

    )



@superuser_required
def course_edit(request, id):

    course = get_object_or_404(
        Course,
        id=id
    )

    teachers = User.objects.filter(
        userprofile__role='teacher'
    )


    if request.method == 'POST':

        course.title = request.POST.get(
            'title'
        )

        teacher_id = request.POST.get(
            'teacher'
        )

        if teacher_id:
            course.teacher = User.objects.get(
                id=teacher_id
            )



        course.description = request.POST.get(
            'description'
        )

        # YANGI QISM
        course.show_blockly = (
                'show_blockly' in request.POST
        )

        course.show_html_compiler = (
                'show_html_compiler' in request.POST
        )

        course.show_compiler = (
                'show_compiler' in request.POST
        )

        course.show_cpp_compiler = (
                'show_cpp_compiler' in request.POST
        )

        course.show_java_compiler = (
                'show_java_compiler' in request.POST
        )



        if request.FILES.get(
            'image'
        ):

            course.image = request.FILES.get(
                'image'
            )

        course.save()

        return redirect(
            'courses_list'
        )

    return render(

        request,

        'admin_panel/course_edit.html',

        {
            'course': course,
            'teachers': teachers
        }

    )



@superuser_required
def course_delete(request, id):

    Course.objects.get(id=id).delete()

    return redirect('courses_list')



@superuser_required
def admin_course_detail(request, course_id):

    course = get_object_or_404(
        Course,
        pk=course_id
    )

    lessons = Lesson.objects.filter(
        course=course
    ).order_by("order")

    return render(

        request,

        "admin_panel/course_detail.html",

        {

            "course": course,

            "lessons": lessons,

        }

    )


@login_required
@require_POST
def enroll_course(request, id):

    course = get_object_or_404(
        Course,
        id=id
    )

    enrollment, created = CourseEnrollment.objects.get_or_create(
        student=request.user,
        course=course,
    )
    if not created:
        if enrollment.status == 'approved':
            messages.info(request, "Siz bu kursda allaqachon tasdiqlangansiz.")
            return redirect('student_courses')
        if enrollment.status == 'pending':
            messages.info(request, "Bu kurs uchun so‘rov allaqachon yuborilgan.")
            return redirect('student_available_courses')

        enrollment.status = 'pending'
        enrollment.save(update_fields=['status'])
        messages.success(request, "Yangi kursga yozilish so‘rovi qayta yuborildi.")
        return redirect('student_available_courses')

    messages.success(
        request,
        "Kursga yozilish so‘rovi yuborildi. Admin yoki o‘qituvchi tasdiqlashini kuting."
    )

    return redirect('student_available_courses')