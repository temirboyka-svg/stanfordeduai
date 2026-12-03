from pathlib import Path
from .common import *

@login_required
def add_question(request, lesson_id):

    lesson = get_object_or_404(
        Lesson,
        id=lesson_id
    )

    if request.method == "POST":
        question_text = (request.POST.get("question") or "").strip()
        if question_text:
            QuestionService.create_question(
                lesson=lesson,
                user=request.user,
                question_text=question_text,
                attachment=request.FILES.get(
                    "attachment"
                )
            )

    return redirect(
        'lesson_detail',
        lesson_id=lesson.id
    )


@login_required
def chat_updates(request, lesson_id):

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    role = profile.role

    if role == "admin" or request.user.is_superuser:

        questions = LessonQuestion.objects.filter(
            lesson_id=lesson_id
        ).order_by('-id')

    elif role == "mentor":

        student_ids = MentorStudent.objects.filter(
            mentor=request.user
        ).values_list(
            'student_id',
            flat=True
        )

        questions = LessonQuestion.objects.filter(
            lesson_id=lesson_id,
            user_id__in=student_ids
        ).order_by('-id')

    else:  # student

        questions = LessonQuestion.objects.filter(
            lesson_id=lesson_id,
            user=request.user
        ).order_by('-id')

    questions = questions.prefetch_related(
        "answers__mentor__userprofile"
    )

    data = []

    for q in questions:

        answers = []

        for a in q.answers.all():
            profile = getattr(a.mentor, "userprofile", None)
            role_labels = {
                "teacher": "O'qituvchi",
                "mentor": "Mentor",
                "admin": "Administrator",
            }
            author_role = role_labels.get(
                profile.role if profile else "",
                "Javob bergan",
            )

            answers.append({

                'answer': a.answer,

                'author_name': a.mentor.get_full_name().strip() or a.mentor.username,

                'author_role': author_role,

                'created_at': timezone.localtime(
                    a.created_at
                ).strftime('%d.%m.%Y %H:%M'),

                'attachment': (
                    a.attachment.url
                    if hasattr(a, 'attachment')
                    and a.attachment
                    else None
                )

            })

        data.append({

            'id': q.id,

            'user': q.user.username,

            'user_name': q.user.get_full_name().strip() or q.user.username,

            'question': q.question,

            'status': q.status,

            'created_at': timezone.localtime(
                q.created_at
            ).strftime('%d.%m.%Y %H:%M'),

            'attachment': (
                q.attachment.url
                if q.attachment
                else None
            ),

            'answers': answers

        })

    return JsonResponse({
        'questions': data
    })


def serve_media(request, path):

    media_root = Path(settings.MEDIA_ROOT).resolve()
    try:
        file_path = (media_root / path).resolve()
    except (ValueError, OSError):
        raise Http404("Invalid path")

    if not file_path.is_relative_to(media_root) or not file_path.is_file():
        raise Http404("File not found")

    normalized_path = file_path.relative_to(media_root).as_posix()
    if normalized_path.casefold().startswith('ebooks/'):
        if not EBook.objects.filter(
            file=normalized_path,
            is_published=True,
        ).exists():
            raise Http404("File not found")
        return FileResponse(
            open(file_path, 'rb'),
            content_type='application/pdf',
        )

    return FileResponse(open(file_path, 'rb'))