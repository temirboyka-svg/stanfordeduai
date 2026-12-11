from .common import *
from django.db.models import Q
from main.permissions import can_access_course, superuser_required
from main.services.lesson_progression import (
    can_access_lesson_by_progress,
    get_lesson_assignments,
)
import json
import logging
import requests
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from urllib.parse import urlparse
from main.services.lesson_guide import (
    get_lesson_guide_materials,
    has_completed_lesson_guides,
    record_guide_page_progress,
    requires_guide_completion,
)

logger = logging.getLogger(__name__)


ONLINE_COMPILERS = {
    'python': {
        'name': 'Python',
        'mode': 'python',
        'language_id': 92,
        'initial_code': 'print("Salom, dunyo!")',
    },
    'cpp': {
        'name': 'C++',
        'mode': 'c_cpp',
        'language_id': 54,
        'initial_code': (
            '#include <iostream>\n\n'
            'int main() {\n'
            '    std::cout << "Salom, dunyo!";\n'
            '    return 0;\n'
            '}'
        ),
    },
    'java': {
        'name': 'Java',
        'mode': 'java',
        'language_id': 62,
        'initial_code': (
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        System.out.println("Salom, dunyo!");\n'
            '    }\n'
            '}'
        ),
    },
}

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
    if not can_access_course(request.user, lesson.course):
        messages.warning(
            request,
            'Kurs darslariga kirish uchun administrator so‘rovingizni '
            'tasdiqlashi kerak.',
        )
        return redirect('course_detail', course_id=lesson.course_id)
    if not can_access_lesson_by_progress(request.user, lesson):
        messages.warning(
            request,
            "Keyingi darsni ochish uchun oldingi darsni o‘zlashtiring: "
            "testdan kamida 60% (o‘tish bali yuqori bo‘lsa, shu bal) oling "
            "va masalalarning kamida yarmini topshiring.",
        )
        return redirect('course_detail', course_id=lesson.course_id)

    guide_completion_required = requires_guide_completion(
        request.user,
        lesson,
    )
    guide_completed = (
        not guide_completion_required
        or has_completed_lesson_guides(request.user, lesson)
    )
    enforce_guide_read = (
        guide_completion_required and not guide_completed
    )

    request.session['lesson_id'] = lesson.id

    # ==========================
    # QUIZ
    # ==========================

    quiz = Quiz.objects.filter(
        lesson=lesson,
        is_active=True
    ).first()

    quiz_attempt = None
    quiz_attempts_count = 0

    if quiz:
        quiz_attempts = QuizAttempt.objects.filter(
            user=request.user,
            quiz=quiz
        )
        quiz_attempts_count = quiz_attempts.count()
        quiz_attempt = quiz_attempts.order_by(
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
    guide_materials = list(get_lesson_guide_materials(lesson))
    guide_progress = {
        progress.material_id: progress
        for progress in LessonMaterialProgress.objects.filter(
            user=request.user,
            material__in=guide_materials,
        )
    }
    for material in guide_materials:
        progress = guide_progress.get(material.id)
        if progress and progress.file_name != material.file.name:
            progress = None
        material.reading_furthest_page = (
            progress.furthest_page if progress else 0
        )
        material.reading_page_count = (
            progress.page_count if progress else 0
        )
        material.reading_completed = bool(
            progress and progress.completed_at
        )

    assignments = list(get_lesson_assignments(lesson, request.user))
    requested_assignment_id = request.GET.get('assignment')
    initial_assignment_id = next(
        (
            str(task.id)
            for task in assignments
            if str(task.id) == requested_assignment_id
        ),
        '',
    )
    if not (
        request.user.is_superuser
        or is_admin(request.user)
        or is_teacher(request.user)
    ):
        from main.services.deadline_service import (
            recompute_student_assignment_penalties,
        )
        from main.services.discipline_service import (
            recompute_lesson_discipline_penalty,
        )
        recompute_student_assignment_penalties(request.user)
        if is_student(request.user):
            recompute_lesson_discipline_penalty(request.user, lesson)

    student_submissions = list(
        AssignmentSubmission.objects.filter(
            assignment__in=assignments,
            student=request.user,
        ).order_by('created_at', 'id')
    )
    attempt_counts = {}
    latest_submissions = {}
    best_scores = {}
    for submission in student_submissions:
        assignment_id = submission.assignment_id
        attempt_counts[assignment_id] = (
            attempt_counts.get(assignment_id, 0) + 1
        )
        latest_submissions[assignment_id] = submission
        best_scores[assignment_id] = max(
            best_scores.get(assignment_id, 0),
            submission.score,
        )

    for task in assignments:
        task.submission_count = attempt_counts.get(task.id, 0)
        task.next_attempt_number = task.submission_count + 1
        task.latest_submission = latest_submissions.get(task.id)

    if (
        request.user.is_superuser
        or is_admin(request.user)
        or is_teacher(request.user)
    ):
        submissions = AssignmentSubmission.objects.filter(
            assignment__lesson=lesson
        ).order_by('created_at')
    elif is_mentor(request.user):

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
            assignment__lesson=lesson,
            student=request.user,
        ).order_by(
            'created_at'
        )




    total_score = sum(best_scores.values())

    max_score = len(assignments) * 5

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
            'guide_materials': guide_materials,
            'guide_completion_required': guide_completion_required,
            'guide_completed': guide_completed,
            'enforce_guide_read': enforce_guide_read,
            'can_track_guide_progress': is_student(request.user),
            'questions': questions,
            'materials': materials,
            'assignments': assignments,
            'initial_assignment_id': initial_assignment_id,
            'assignment_open_notice': bool(
                initial_assignment_id and is_student(request.user)
            ),
            'submissions': submissions,
            'replies': replies,
            'total_score': total_score,
            'max_score': max_score,
            'progress': progress,
            'quiz': quiz,
            'quiz_attempt': quiz_attempt,
            'quiz_attempts_count': quiz_attempts_count,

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
@require_POST
def record_lesson_guide_progress_view(request, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not can_access_course(request.user, lesson.course):
        return JsonResponse(
            {'success': False, 'error': 'Course enrollment is not approved.'},
            status=403,
        )
    if not is_student(request.user):
        return JsonResponse(
            {'success': False, 'error': 'Faqat o‘quvchilar o‘qish holatini saqlashi mumkin.'},
            status=403,
        )
    if not can_access_lesson_by_progress(request.user, lesson):
        return JsonResponse(
            {
                'success': False,
                'error': 'Avval oldingi darsni o‘zlashtiring.',
            },
            status=403,
        )
    try:
        material_id = int(request.POST.get('material_id', ''))
        page_number = int(request.POST.get('page_number', ''))
        page_count = int(request.POST.get('page_count', ''))
    except (TypeError, ValueError):
        return JsonResponse(
            {'success': False, 'error': 'Sahifa ma’lumotlari noto‘g‘ri.'},
            status=400,
        )

    material = get_object_or_404(
        LessonMaterial,
        id=material_id,
        lesson=lesson,
    )
    try:
        progress = record_guide_page_progress(
            request.user,
            material,
            page_number,
            page_count,
        )
    except ValueError as error:
        return JsonResponse(
            {'success': False, 'error': str(error)},
            status=400,
        )

    return JsonResponse({
        'success': True,
        'completed': bool(progress.completed_at),
        'all_guides_completed': has_completed_lesson_guides(
            request.user,
            lesson,
        ),
        'furthest_page': progress.furthest_page,
    })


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
    compiler = ONLINE_COMPILERS.get(language)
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
            'compiler_language': language,
            'compiler_mode': compiler['mode'],
            'initial_code': compiler['initial_code'],
            'backend_configured': bool(settings.JUDGE0_API_URL),
            'lesson': lesson,
        }
    )


@login_required(login_url='/login/')
def online_compiler_run_view(request, language):
    compiler = ONLINE_COMPILERS.get(language)
    if compiler is None:
        raise Http404

    if request.method != 'POST':
        return JsonResponse(
            {'error': 'Faqat POST so‘rovi qabul qilinadi.'},
            status=405,
        )

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {'error': 'So‘rov ma’lumotlari noto‘g‘ri.'},
            status=400,
        )

    if not isinstance(payload, dict):
        return JsonResponse(
            {'error': 'So‘rov ma’lumotlari noto‘g‘ri.'},
            status=400,
        )

    source_code = payload.get('source_code')
    stdin = payload.get('stdin', '')
    if not isinstance(source_code, str) or not source_code.strip():
        return JsonResponse(
            {'error': 'Avval kod yozing.'},
            status=400,
        )
    if not isinstance(stdin, str):
        return JsonResponse(
            {'error': 'Kiritish ma’lumoti matn bo‘lishi kerak.'},
            status=400,
        )
    if len(source_code) > 50000 or len(stdin) > 10000:
        return JsonResponse(
            {'error': 'Kod yoki kiritish ma’lumoti juda uzun.'},
            status=413,
        )

    api_url = settings.JUDGE0_API_URL
    if not api_url:
        return JsonResponse(
            {'error': 'Compiler xizmati sozlanmagan (JUDGE0_API_URL).'},
            status=503,
        )

    headers = {'Accept': 'application/json'}
    if settings.JUDGE0_API_KEY:
        headers['X-RapidAPI-Key'] = settings.JUDGE0_API_KEY
        hostname = urlparse(api_url).hostname
        if hostname and hostname.endswith('.rapidapi.com'):
            headers['X-RapidAPI-Host'] = hostname

    try:
        response = requests.post(
            f'{api_url}/submissions',
            params={
                'base64_encoded': 'false',
                'wait': 'true',
            },
            json={
                'source_code': source_code,
                'language_id': compiler['language_id'],
                'stdin': stdin,
                'cpu_time_limit': 2,
                'wall_time_limit': 5,
                'memory_limit': 256000,
            },
            headers=headers,
            timeout=(3, 30),
        )
        response.raise_for_status()
    except requests.Timeout:
        logger.warning('Judge0 request timed out for %s.', language)
        return JsonResponse(
            {'error': 'Compiler javobi vaqtida kelmadi.'},
            status=504,
        )
    except requests.HTTPError as error:
        response_status = (
            error.response.status_code
            if error.response is not None
            else None
        )
        logger.warning(
            'Judge0 returned HTTP %s for %s.',
            response_status,
            language,
        )
        if response_status in (401, 403):
            message = (
                'Compiler xizmati ruxsat bermadi. '
                'JUDGE0_API_KEY va JUDGE0_API_URL sozlamalarini tekshiring.'
            )
        elif response_status == 429:
            message = 'Compiler xizmatining so‘rovlar limiti tugadi.'
        else:
            message = (
                f'Compiler xizmati HTTP {response_status} xatosini qaytardi.'
            )
        return JsonResponse({'error': message}, status=502)
    except requests.ConnectionError:
        logger.exception('Could not connect to Judge0 for %s.', language)
        return JsonResponse(
            {
                'error': (
                    'Compiler serveriga ulanib bo‘lmadi. '
                    'JUDGE0_API_URL manzili va server internet aloqasini tekshiring.'
                )
            },
            status=502,
        )
    except requests.RequestException:
        logger.exception('Judge0 request failed for %s.', language)
        return JsonResponse(
            {'error': 'Compiler xizmatiga so‘rov yuborib bo‘lmadi.'},
            status=502,
        )

    try:
        result = response.json()
    except ValueError:
        return JsonResponse(
            {'error': 'Compiler xizmati noto‘g‘ri javob qaytardi.'},
            status=502,
        )

    if not isinstance(result, dict):
        return JsonResponse(
            {'error': 'Compiler xizmati noto‘g‘ri javob qaytardi.'},
            status=502,
        )

    status = result.get('status')
    return JsonResponse({
        'stdout': result.get('stdout') or '',
        'stderr': result.get('stderr') or '',
        'compile_output': result.get('compile_output') or '',
        'status': status.get('description', '') if isinstance(status, dict) else '',
        'time': result.get('time'),
        'memory': result.get('memory'),
    })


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