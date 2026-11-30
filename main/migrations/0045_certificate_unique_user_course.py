from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0044_userprofile_class_name'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='certificate',
            unique_together={('user', 'course')},
        ),
    ]
