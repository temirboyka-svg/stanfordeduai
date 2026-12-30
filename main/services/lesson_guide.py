from django.db import transaction
from django.utils import timezone

from main.models import LessonMaterial, LessonMaterialProgress
from main.permissions import is_student


MAX_GUIDE_PAGES = 10000


def uses_lesson_video(lesson):
    return lesson.lesson_type == 'video' and bool(lesson.video_url)


def get_lesson_guide_materials(lesson):
    return LessonMaterial.objects.filter(
        lesson=lesson,
        file__iendswith='.pdf',
    ).order_by('id')


def requires_guide_completion(user, lesson):
    return (
        is_student(user)
        and not uses_lesson_video(lesson)
        and get_lesson_guide_materials(lesson).exists()
    )


def has_completed_lesson_guides(user, lesson):
    materials = list(get_lesson_guide_materials(lesson))
    return bool(materials) and all(
        LessonMaterialProgress.objects.filter(
            user=user,
            material=material,
            file_name=material.file.name,
            completed_at__isnull=False,
        ).exists()
        for material in materials
    )


@transaction.atomic
def record_guide_page_progress(user, material, page_number, page_count):
    if not material.file.name.lower().endswith('.pdf'):
        raise ValueError('Faqat PDF qo‘llanma sahifalarini qayd etish mumkin.')
    if (
        page_count < 1
        or page_count > MAX_GUIDE_PAGES
        or page_number < 1
        or page_number > page_count
    ):
        raise ValueError('Sahifa raqami noto‘g‘ri.')

    progress, _ = LessonMaterialProgress.objects.select_for_update().get_or_create(
        user=user,
        material=material,
    )
    if progress.file_name != material.file.name:
        progress.file_name = material.file.name
        progress.furthest_page = 0
        progress.page_count = 0
        progress.completed_at = None

    if progress.page_count and progress.page_count != page_count:
        progress.furthest_page = 0
        progress.completed_at = None

    if progress.completed_at:
        return progress

    if page_number > progress.furthest_page + 1:
        raise ValueError('Avvalgi sahifalarni ketma-ket o‘qing.')

    progress.page_count = page_count
    progress.file_name = material.file.name
    progress.furthest_page = max(progress.furthest_page, page_number)
    if progress.furthest_page == page_count:
        progress.completed_at = timezone.now()
    progress.save(update_fields=[
        'page_count',
        'file_name',
        'furthest_page',
        'completed_at',
        'updated_at',
    ])
    return progress
