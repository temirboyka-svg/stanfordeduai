from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("quiz", "0004_question_uzbek_choices"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="question",
            name="time_limit",
        ),
    ]
