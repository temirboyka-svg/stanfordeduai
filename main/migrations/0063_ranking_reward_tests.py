from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0062_assignment_reward_reason'),
    ]

    operations = [
        migrations.AlterField(
            model_name='rankingrewardaward',
            name='reason',
            field=models.TextField(
                default='Tanlangan davrda test va vazifalar natijalari bo‘yicha TOP 5 rag‘bati.',
            ),
        ),
    ]
