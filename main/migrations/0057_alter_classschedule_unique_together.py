from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('main', '0056_classschedule_assignment_schedule_fields'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='classschedule',
            unique_together={('teacher', 'schedule_date', 'period')},
        ),
    ]
