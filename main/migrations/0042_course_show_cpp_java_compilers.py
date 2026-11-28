from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0041_question_choice'),
    ]

    operations = [
        migrations.AddField(
            model_name='course',
            name='show_cpp_compiler',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='course',
            name='show_java_compiler',
            field=models.BooleanField(default=False),
        ),
    ]
