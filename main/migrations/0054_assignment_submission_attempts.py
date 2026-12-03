from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0053_lesson_video_completion'),
    ]

    operations = [
        migrations.AddField(
            model_name='assignmentsubmission',
            name='attempt_number',
            field=models.PositiveSmallIntegerField(default=1),
        ),
        migrations.AddField(
            model_name='assignmentsubmission',
            name='unadjusted_score',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
    ]
