from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0048_ranking_reward_campaign'),
    ]

    operations = [
        migrations.AddField(
            model_name='certificate',
            name='reward_points',
            field=models.PositiveSmallIntegerField(default=10),
        ),
    ]
