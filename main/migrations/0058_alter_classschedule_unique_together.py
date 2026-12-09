from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('main', '0057_add_classschedule_details'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='classschedule',
            unique_together={('teacher', 'schedule_date', 'period')},
        ),
    ]
