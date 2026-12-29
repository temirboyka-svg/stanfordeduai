from django.core.management.base import BaseCommand

from main.models import Assignment


class Command(BaseCommand):
    help = (
        'Jadvali o‘chirilgan, topshiriqsiz yetim avtomatik vazifalarni '
        'o‘chiradi. --apply bo‘lmasa faqat ro‘yxatni ko‘rsatadi.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        orphans = Assignment.objects.filter(
            schedule__isnull=True,
            scheduled_for__isnull=False,
            assignmentsubmission__isnull=True,
        ).distinct()

        for assignment in orphans.select_related('lesson'):
            self.stdout.write(
                f'#{assignment.id} {assignment.title} '
                f'(dars {assignment.lesson_id}, {assignment.scheduled_for})'
            )

        count = orphans.count()
        if not options['apply']:
            self.stdout.write(
                f'{count} ta vazifa topildi. O‘chirish uchun --apply bering.'
            )
            return

        orphans.delete()
        self.stdout.write(self.style.SUCCESS(f'{count} ta vazifa o‘chirildi.'))
