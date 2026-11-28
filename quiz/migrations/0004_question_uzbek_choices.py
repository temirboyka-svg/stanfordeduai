from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("quiz", "0003_studentanswer_selected_option"),
    ]

    operations = [
        migrations.AlterField(
            model_name="question",
            name="question_type",
            field=models.CharField(
                choices=[
                    ("single", "Bitta to'g'ri javob"),
                    ("multiple", "Bir nechta to'g'ri javob"),
                    ("true_false", "To'g'ri / Noto'g'ri"),
                    ("short_text", "Qisqa matnli javob"),
                    ("essay", "Yozma javob (insho)"),
                    ("code", "Dasturlash kodi"),
                ],
                default="single",
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="question",
            name="difficulty",
            field=models.CharField(
                choices=[
                    ("easy", "Oson"),
                    ("medium", "O'rtacha"),
                    ("hard", "Qiyin"),
                ],
                default="easy",
                max_length=20,
            ),
        ),
    ]
