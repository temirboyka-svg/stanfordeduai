from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from main.models import RankingRewardCampaign
from main.services.ranking_reward_service import (
    process_ranking_reward_campaign,
)


class Command(BaseCommand):
    help = 'Activate and finalize due weekly ranking reward campaigns.'

    def handle(self, *args, **options):
        now = timezone.now()
        campaigns = RankingRewardCampaign.objects.filter(
            Q(status='scheduled', start_at__lte=now)
            | Q(status='active', end_at__lte=now)
        ).order_by('start_at', 'pk')

        processed_count = 0
        for campaign in campaigns.iterator():
            process_ranking_reward_campaign(campaign)
            processed_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'{processed_count} ta kampaniya tekshirildi.'
            )
        )
