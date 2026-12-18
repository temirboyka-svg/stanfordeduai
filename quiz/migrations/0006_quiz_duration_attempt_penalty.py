from django.db import migrations, models


def set_quiz_duration(apps, schema_editor):
    Quiz = apps.get_model("quiz", "Quiz")
    Quiz.objects.using(schema_editor.connection.alias).update(time_limit=5)


class Migration(migrations.Migration):

    dependencies = [
        ("quiz", "0005_remove_question_time_limit"),
    ]

    operations = [
        migrations.AlterField(
            model_name="quiz",
            name="time_limit",
            field=models.PositiveIntegerField(default=5, help_text="Minute"),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="penalty_percent",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.RunPython(set_quiz_duration, migrations.RunPython.noop),
    ]
