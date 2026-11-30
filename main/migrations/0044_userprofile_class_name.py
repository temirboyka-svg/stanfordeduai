from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0043_merge_0038_ai_grading_0042'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='class_name',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
    ]
