from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0050_userprofile_club_memberships'),
    ]

    operations = [
        migrations.AddField(
            model_name='academicdisciplinepenalty',
            name='is_dismissed',
            field=models.BooleanField(default=False),
        ),
    ]
