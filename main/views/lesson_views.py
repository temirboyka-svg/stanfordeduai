from .common import *
from main.permissions import superuser_required

@login_required(login_url='/login/')
def python_course_view(request):

    course = Course.objects.first()

    lessons = (
        Lesson.objects.filter(course=course).order_by('order')
        if course
        else Lesson.objects.none()
    )

    passed_lessons = Result.objects.filter(

        user=request.user,

        percentage__gte=80

    ).values_list(

        'lesson__order',

        flat=True

    )

    return render(
        request,
        'courses/python_course.html',
        {
            'course': course,

            'lessons': lessons,

            'passed_lessons': passed_lessons
        }
    )


@login_required(login_url='/login/')
def lesson_detail_view(request, lesson_id):

    lesson = get_object_or_404(
        Lesson,
        id=lesson_id
    )

    video_url = lesson.video_url

    if "youtu.be/" in video_url:
        video_id = video_url.split("youtu.be/")[1].split("?")[0]
        video_url = f"https://www.youtube.com/embed/{video_id}"

    elif "watch?v=" in video_url:
        video_id = video_url.split("v=")[1].split("&")[0]
        video_url = f"https://www.youtube.com/embed/{video_id}"


    request.session['lesson_id'] = lesson.id

    # ==========================
    # QUIZ
    # ==========================

    quiz = Quiz.objects.filter(
        lesson=lesson,
        is_active=True
    ).first()

    quiz_attempt = None

    if quiz:
        quiz_attempt = QuizAttempt.objects.filter(
            user=request.user,
            quiz=quiz
        ).order_by(
            "-attempt_number"
        ).first()




    if is_admin(request.user):

        questions = LessonQuestion.objects.filter(
            lesson=lesson
        ).order_by('-id')

    elif is_mentor(request.user):

        student_ids = MentorStudent.objects.filter(

            mentor=request.user

        ).values_list(

            'student_id',

            flat=True

        )

        questions = LessonQuestion.objects.filter(

            lesson=lesson,

            user_id__in=student_ids

        ).order_by('-id')

    else:

        questions = LessonQuestion.objects.filter(
            lesson=lesson,
            user=request.user
        ).order_by('-id')

    materials = LessonMaterial.objects.filter(
        lesson=lesson
    )

    assignments = Assignment.objects.filter(
        lesson=lesson
    )

    submitted_assignments = AssignmentSubmission.objects.filter(
        student=request.user
    ).values_list(
        'assignment_id',
        flat=True
    )

    if is_mentor(request.user):

        student_ids = MentorStudent.objects.filter(

            mentor=request.user

        ).values_list(

            'student_id',

            flat=True

        )

        submissions = AssignmentSubmission.objects.filter(

            assignment__lesson=lesson,

            student_id__in=student_ids

        ).order_by(

            'created_at'

        )

    else:

        submissions = AssignmentSubmission.objects.filter(

            assignment__lesson=lesson

        ).order_by(

            'created_at'

        )




    student_submissions = AssignmentSubmission.objects.filter(
        assignment__lesson=lesson,
        student=request.user
    )

    total_score = sum(
        s.score for s in student_submissions
    )

    max_score = assignments.count() * 5

    progress = 0

    if max_score > 0:
        progress = int(
            (total_score / max_score) * 100
        )




    replies = AssignmentReply.objects.all()

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    return render(
        request,
        'lessons/lesson_detail.html',
        {
            'lesson': lesson,
            'video_url': video_url,
            'questions': questions,
            'materials': materials,
            'assignments': assignments,
            'submissions': submissions,
            'replies': replies,
            'total_score': total_score,
            'max_score': max_score,
            'progress': progress,
            'submitted_assignments': submitted_assignments,
            'quiz': quiz,
            'quiz_attempt': quiz_attempt,

            'is_mentor': (
                    profile.role == 'mentor'
                    or
                    profile.role == 'admin'
                    or
                    request.user.is_superuser
            ),
        }
    )


@login_required(login_url='/login/')
def compiler_view(request):

    lesson_id = request.GET.get('lesson')

    return render(
        request,
        'lessons/compiler.html',
        {
            'lesson_id': lesson_id
        }
    )


@login_required(login_url='/login/')
def online_compiler_view(request, language):
    compilers = {
        'cpp': {
            'name': 'C++',
            'url': 'https://onecompiler.com/embed/cpp',
        },
        'java': {
            'name': 'Java',
            'url': 'https://onecompiler.com/embed/java',
        },
    }
    compiler = compilers.get(language)
    if compiler is None:
        raise Http404

    lesson = None
    lesson_id = request.GET.get('lesson')
    if lesson_id is not None:
        try:
            lesson_id = int(lesson_id)
        except ValueError:
            raise Http404
        lesson = get_object_or_404(Lesson, pk=lesson_id)

    return render(
        request,
        'lessons/online_compiler.html',
        {
            'compiler_name': compiler['name'],
            'compiler_url': compiler['url'],
            'lesson': lesson,
        }
    )


@login_required(login_url='/login/')
def html_compiler_view(request):
    return render(
        request,
        'lessons/html_compiler.html'
    )


def blockly_lab(request):

    return render(
        request,
        'ai/blockly_lab.html'
    )



@superuser_required
def lessons_list(request):

    lessons = Lesson.objects.select_related(
        'course'
    ).order_by(
        'course',
        'order'
    )

    return render(
        request,
        'admin_panel/lessons.html',
        {
            'lessons': lessons
        }
    )



@superuser_required
def lesson_add(request, course_id=None):

    course = None

    if course_id:

        course = get_object_or_404(
            Course,
            pk=course_id
        )

    if request.method == "POST":

        if course:

            selected_course = course

        else:

            course_pk = request.POST.get("course")

            selected_course = get_object_or_404(
                Course,
                pk=course_pk
            )

        Lesson.objects.create(

            course=selected_course,

            title=request.POST.get("title"),

            video_url=request.POST.get("video_url"),

            content=request.POST.get("content"),

            qr_image=request.POST.get("qr_image") or None,

            order=request.POST.get("order") or 1,

        )

        return redirect(
            "course_detail",
            selected_course.id
        )

    courses = Course.objects.all()

    return render(

        request,

        "admin_panel/lesson_add.html",

        {

            "course": course,

            "courses": courses,

        }

    )



@superuser_required
def lesson_edit(request, id):

    lesson = get_object_or_404(
        Lesson,
        id=id
    )

    courses = Course.objects.all()

    if request.method == 'POST':

        lesson.course_id = request.POST.get(
            'course'
        )

        lesson.title = request.POST.get(
            'title'
        )

        lesson.video_url = request.POST.get(
            'video_url'
        )

        lesson.content = request.POST.get(
            'content'
        )

        lesson.qr_image = request.POST.get(
            'qr_image'
        )

        lesson.order = request.POST.get(
            'order'
        )

        lesson.save()

        return redirect(
            'lessons_list'
        )

    return render(

        request,

        'admin_panel/lesson_edit.html',

        {
            'lesson': lesson,
            'courses': courses
        }

    )



@superuser_required
def lesson_delete(request, id):

    Lesson.objects.get(
        id=id
    ).delete()

    return redirect(
        'lessons_list'
    )