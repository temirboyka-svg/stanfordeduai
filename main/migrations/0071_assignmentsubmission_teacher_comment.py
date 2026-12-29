from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0070_classschedule_exam_classschedule_project'),
    ]

    operations = [
        migrations.AddField(
            model_name='assignmentsubmission',
            name='teacher_comment',
            field=models.TextField(blank=True, default=''),
        ),
    ]
