from django.db import migrations, models


def update_existing_award_reasons(apps, schema_editor):
    RankingRewardAward = apps.get_model('main', 'RankingRewardAward')
    awards = RankingRewardAward.objects.filter(
        reason__icontains='e’tirofi',
    ).select_related(
        'campaign',
        'campaign__course',
    )
    for award in awards.iterator():
        award.reason = (
            f'{award.campaign.target_class_name} sinfi, '
            f'{award.campaign.course.title} kursi bo‘yicha '
            f'TOP {award.rank} natija — +{award.reward_points} rag‘bat balli.'
        )
        award.save(update_fields=['reason'])


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0061_lesson_material_progress'),
    ]

    operations = [
        migrations.RunPython(
            update_existing_award_reasons,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name='rankingrewardaward',
            name='reason',
            field=models.TextField(
                default='Tanlangan davrda puxta bajarilgan vazifalar bo‘yicha TOP 5 rag‘bati.',
            ),
        ),
    ]
