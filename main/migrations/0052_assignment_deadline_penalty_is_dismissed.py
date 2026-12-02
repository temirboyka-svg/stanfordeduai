from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0051_academic_discipline_penalty_is_dismissed'),
    ]

    operations = [
        migrations.AddField(
            model_name='assignmentdeadlinepenalty',
            name='is_dismissed',
            field=models.BooleanField(default=False),
        ),
    ]
