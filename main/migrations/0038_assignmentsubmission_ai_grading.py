from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("main", "0037_remove_course_course_page"),
    ]

    operations = [
        migrations.AddField(
            model_name="assignmentsubmission",
            name="ai_score",
            field=models.PositiveSmallIntegerField(
                blank=True,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="assignmentsubmission",
            name="ai_feedback",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="assignmentsubmission",
            name="ai_resources",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="assignmentsubmission",
            name="ai_graded_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
