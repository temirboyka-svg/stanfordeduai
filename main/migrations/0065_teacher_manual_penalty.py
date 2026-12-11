from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0064_teacher_recognition_reward'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='TeacherManualPenalty',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('class_name', models.CharField(max_length=100)),
                ('reason_code', models.CharField(choices=[
                    ('late_arrival', 'Kech qolish'),
                    ('without_uniform', 'Formasiz kelish'),
                    ('excess_cash', 'Ortiqcha pul olib kelish'),
                    ('academic_irresponsibility', 'Akademik mas’uliyatsizlik'),
                    ('littering', 'Atrof-muhitni ifloslantirish'),
                    ('wasting_time', 'Vaqtni behuda sarflash'),
                    ('excessive_makeup', 'Ortiqcha pardoz-andoz'),
                    ('wearing_jewelry', 'Tilla taqinchoqlar taqish'),
                    ('without_school_supplies', 'O‘quv-qurolsiz kelish'),
                    ('excessive_snacks', 'Ortiqcha yegulik sotib olish'),
                    ('breaking_rules', 'Ichki tartib-qoidani buzish'),
                    ('unexcused_absence', 'Ogohlantirishsiz darsga kelmaslik'),
                    ('academic_cheating', 'Akademik g‘irromlik'),
                    ('smartphone_use', 'Smartfondan foydalanish'),
                    ('disrupting_lesson', 'Darsga halaqit berish'),
                    ('property_damage', 'Boshqalar mulkiga zarar yetkazish'),
                    ('lying', 'Yolg‘on gapirish'),
                    ('document_forgery', 'Baho va hujjatlarni soxtalashtirish'),
                    ('fighting', 'Boshqalar bilan urushish'),
                    ('nickname_mocking', 'Laqab to‘qish'),
                    ('swearing', 'So‘kinish'),
                    ('violence', 'Zo‘ravonlik alomatlari'),
                    ('harmful_habits', 'Zararli odatlarni amalga oshirish'),
                    ('insulting', 'Haqoratlash'),
                    ('leaving_school', 'Maktab hududini ruxsatsiz tark etish'),
                    ('disrespect', 'Ustozlar va boshqalarga hurmatsizlik'),
                ], max_length=64)),
                ('penalty_points', models.PositiveSmallIntegerField()),
                ('details', models.TextField(blank=True, default='')),
                ('status', models.CharField(choices=[
                    ('pending', 'Mentor tasdig‘ini kutmoqda'),
                    ('approved', 'Mentor tasdiqladi'),
                ], default='pending', max_length=20)),
                ('approved_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('approved_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='approved_manual_penalties', to=settings.AUTH_USER_MODEL)),
                ('student', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='manual_penalties_received', to=settings.AUTH_USER_MODEL)),
                ('teacher', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='manual_penalties_given', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('-created_at',),
            },
        ),
    ]
