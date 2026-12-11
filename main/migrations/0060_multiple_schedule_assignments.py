from django.db import migrations, models
import django.db.models.deletion


def preserve_schedule_assignment_templates(apps, schema_editor):
    ClassSchedule = apps.get_model('main', 'ClassSchedule')
    Assignment = apps.get_model('main', 'Assignment')
    database = schema_editor.connection.alias

    for schedule in ClassSchedule.objects.using(database).exclude(
        assignment_template__isnull=True,
    ).iterator():
        schedule.assignment_templates.add(schedule.assignment_template_id)
        Assignment.objects.using(database).filter(
            schedule_id=schedule.id,
            scheduled_for__isnull=False,
        ).update(schedule_template_id=schedule.assignment_template_id)


def restore_single_schedule_assignment_template(apps, schema_editor):
    ClassSchedule = apps.get_model('main', 'ClassSchedule')
    database = schema_editor.connection.alias

    for schedule in ClassSchedule.objects.using(database).all().iterator():
        template_id = schedule.assignment_templates.values_list(
            'id',
            flat=True,
        ).first()
        if template_id:
            ClassSchedule.objects.using(database).filter(
                id=schedule.id,
            ).update(assignment_template_id=template_id)


class Migration(migrations.Migration):
    dependencies = [
        ('main', '0059_remove_duplicate_schedule_assignments'),
    ]

    operations = [
        migrations.AddField(
            model_name='assignment',
            name='schedule_template',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='scheduled_assignments',
                to='main.assignment',
            ),
        ),
        migrations.AddField(
            model_name='classschedule',
            name='assignment_templates',
            field=models.ManyToManyField(
                blank=True,
                related_name='class_schedules',
                to='main.assignment',
            ),
        ),
        migrations.RunPython(
            preserve_schedule_assignment_templates,
            restore_single_schedule_assignment_template,
        ),
        migrations.RemoveField(
            model_name='classschedule',
            name='assignment_template',
        ),
    ]
