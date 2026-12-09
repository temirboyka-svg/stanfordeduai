from django.db import migrations


def remove_duplicate_schedule_assignments(apps, schema_editor):
    Assignment = apps.get_model('main', 'Assignment')
    AssignmentSubmission = apps.get_model('main', 'AssignmentSubmission')

    for schedule in apps.get_model('main', 'ClassSchedule').objects.filter(
        assignment_template__isnull=False,
        schedule_date__isnull=False,
    ):
        submitted_assignment_ids = AssignmentSubmission.objects.filter(
            assignment__schedule_id=schedule.id,
        ).values_list('assignment_id', flat=True)
        Assignment.objects.filter(
            schedule_id=schedule.id,
        ).exclude(
            scheduled_for=schedule.schedule_date,
        ).exclude(
            id__in=submitted_assignment_ids,
        ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('main', '0058_alter_classschedule_unique_together'),
    ]

    operations = [
        migrations.RunPython(
            remove_duplicate_schedule_assignments,
            migrations.RunPython.noop,
        ),
    ]
