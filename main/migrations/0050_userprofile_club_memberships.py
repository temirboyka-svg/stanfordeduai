from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0049_certificate_reward_points'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='club_memberships',
            field=models.TextField(blank=True, default=''),
        ),
    ]
