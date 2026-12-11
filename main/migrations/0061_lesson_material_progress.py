from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('main', '0060_multiple_schedule_assignments'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='lesson',
            name='video_url',
            field=models.URLField(blank=True, default=''),
        ),
        migrations.CreateModel(
            name='LessonMaterialProgress',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                (
                    'furthest_page',
                    models.PositiveIntegerField(default=0),
                ),
                (
                    'page_count',
                    models.PositiveIntegerField(default=0),
                ),
                (
                    'file_name',
                    models.CharField(blank=True, max_length=255),
                ),
                (
                    'completed_at',
                    models.DateTimeField(blank=True, null=True),
                ),
                (
                    'updated_at',
                    models.DateTimeField(auto_now=True),
                ),
                (
                    'material',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='reading_progress',
                        to='main.lessonmaterial',
                    ),
                ),
                (
                    'user',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='lesson_material_progress',
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                'unique_together': {('user', 'material')},
            },
        ),
    ]
