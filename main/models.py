from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify


TEACHER_MANUAL_PENALTY_REASON_OPTIONS = (
    ('late_arrival', 'Kech qolish', 1),
    ('without_uniform', 'Formasiz kelish', 2),
    ('excess_cash', 'Ortiqcha pul olib kelish', 3),
    ('academic_irresponsibility', 'Akademik mas’uliyatsizlik', 3),
    ('littering', 'Atrof-muhitni ifloslantirish', 4),
    ('wasting_time', 'Vaqtni behuda sarflash', 4),
    ('excessive_makeup', 'Ortiqcha pardoz-andoz', 4),
    ('wearing_jewelry', 'Tilla taqinchoqlar taqish', 4),
    ('without_school_supplies', 'O‘quv-qurolsiz kelish', 4),
    ('excessive_snacks', 'Ortiqcha yegulik sotib olish', 5),
    ('breaking_rules', 'Ichki tartib-qoidani buzish', 6),
    ('unexcused_absence', 'Ogohlantirishsiz darsga kelmaslik', 6),
    ('academic_cheating', 'Akademik g‘irromlik', 6),
    ('smartphone_use', 'Smartfondan foydalanish', 7),
    ('disrupting_lesson', 'Darsga halaqit berish', 7),
    ('property_damage', 'Boshqalar mulkiga zarar yetkazish', 8),
    ('lying', 'Yolg‘on gapirish', 8),
    ('document_forgery', 'Baho va hujjatlarni soxtalashtirish', 8),
    ('fighting', 'Boshqalar bilan urushish', 9),
    ('nickname_mocking', 'Laqab to‘qish', 10),
    ('swearing', 'So‘kinish', 10),
    ('violence', 'Zo‘ravonlik alomatlari', 10),
    ('harmful_habits', 'Zararli odatlarni amalga oshirish', 11),
    ('insulting', 'Haqoratlash', 11),
    ('leaving_school', 'Maktab hududini ruxsatsiz tark etish', 12),
    ('disrespect', 'Ustozlar va boshqalarga hurmatsizlik', 12),
)
TEACHER_MANUAL_PENALTY_REASON_CHOICES = tuple(
    (code, label)
    for code, label, _ in TEACHER_MANUAL_PENALTY_REASON_OPTIONS
)
TEACHER_MANUAL_PENALTY_POINTS = {
    code: points
    for code, _, points in TEACHER_MANUAL_PENALTY_REASON_OPTIONS
}



class Test(models.Model):

    lesson = models.ForeignKey(

        'Lesson',

        on_delete=models.CASCADE,

        null=True,

        blank=True

    )

    question = models.TextField()

    option1 = models.CharField(
        max_length=255
    )

    option2 = models.CharField(
        max_length=255
    )

    option3 = models.CharField(
        max_length=255
    )

    option4 = models.CharField(
        max_length=255
    )

    correct_answer = models.CharField(
        max_length=255
    )

    image = models.ImageField(
        upload_to="tests/",
        blank=True,
        null=True,
    )

    code = models.TextField(
        blank=True,
        default=""
    )

    explanation = models.TextField(
        blank=True,
        default=""
    )

    difficulty = models.CharField(
        max_length=20,
        choices=[
            ("easy", "Easy"),
            ("medium", "Medium"),
            ("hard", "Hard"),
        ],
        default="easy"
    )

    points = models.PositiveIntegerField(
        default=1
    )

    time_limit = models.PositiveIntegerField(
        default=60,
        help_text="Seconds"
    )

    is_active = models.BooleanField(
        default=True
    )

    order = models.PositiveIntegerField(
        default=1
    )





class Question(models.Model):

    QUESTION_TYPES = [

        ("single", "Single Choice"),

        ("multiple", "Multiple Choice"),

        ("true_false", "True / False"),

        ("text", "Short Answer"),

        ("code", "Code"),

        ("essay", "Essay"),

    ]

    test = models.ForeignKey(
        Test,
        on_delete=models.CASCADE,
        related_name="questions"
    )

    title = models.TextField()

    image = models.ImageField(
        upload_to="questions/",
        blank=True,
        null=True
    )

    code = models.TextField(
        blank=True
    )

    explanation = models.TextField(
        blank=True
    )

    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPES,
        default="single"
    )

    difficulty = models.CharField(
        max_length=20,
        default="easy"
    )

    points = models.PositiveIntegerField(
        default=1
    )

    time_limit = models.PositiveIntegerField(
        default=60
    )

    order = models.PositiveIntegerField(
        default=1
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        ordering = ["order"]

    def __str__(self):

        return self.title[:60]





class Choice(models.Model):

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="choices"
    )

    text = models.TextField()

    image = models.ImageField(
        upload_to="choices/",
        blank=True,
        null=True
    )

    is_correct = models.BooleanField(
        default=False
    )

    order = models.PositiveIntegerField(
        default=1
    )

    def __str__(self):

        return self.text[:50]



class Result(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    lesson = models.ForeignKey(
        'Lesson',
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    score = models.IntegerField()

    total_questions = models.IntegerField(
        default=10
    )

    percentage = models.IntegerField(
        default=0
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        unique_together = (
            'user',
            'lesson'
        )

    def __str__(self):

        return f"{self.user.username} - {self.score}"



class Course(models.Model):

    
    teacher = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='teacher_courses'
    )


    title = models.CharField(
        max_length=200
    )

    description = models.TextField()

    image = models.ImageField(
        upload_to='courses/'
    )

    show_blockly = models.BooleanField(
        default=False
    )

    show_html_compiler = models.BooleanField(
        default=False
    )

    show_compiler = models.BooleanField(
        default=False
    )

    show_cpp_compiler = models.BooleanField(
        default=False
    )

    show_java_compiler = models.BooleanField(
        default=False
    )



    def __str__(self):

        return self.title



class Lesson(models.Model):
    LESSON_TYPE_CHOICES = (
        ('video', 'Video darslik'),
        ('pdf', 'PDF darslik'),
    )

    course = models.ForeignKey(

        Course,

        on_delete=models.CASCADE

    )

    title = models.CharField(
        max_length=200
    )

    video_url = models.URLField(
        blank=True,
        default='',
    )

    lesson_type = models.CharField(
        max_length=10,
        choices=LESSON_TYPE_CHOICES,
        default='video',
    )

    pdf_file = models.FileField(
        upload_to='lesson_pdfs/',
        blank=True,
    )

    content = models.TextField()

    qr_image = models.URLField(

        blank=True,

        null=True

    )


    order = models.IntegerField(
        default=1
    )

    def __str__(self):

        return self.title


class ClassSchedule(models.Model):
    WEEKDAY_CHOICES = (
        (1, 'Dushanba'),
        (2, 'Seshanba'),
        (3, 'Chorshanba'),
        (4, 'Payshanba'),
        (5, 'Juma'),
    )

    PERIOD_CHOICES = tuple((number, f'{number}-dars') for number in range(1, 9))

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='class_schedules',
    )
    course = models.ForeignKey(
        'Course',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='schedule_entries',
    )
    weekday = models.IntegerField(choices=WEEKDAY_CHOICES)
    period = models.IntegerField(choices=PERIOD_CHOICES)
    schedule_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    subject = models.CharField(max_length=100)
    class_name = models.CharField(max_length=100)
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='schedule_entries',
    )
    exam = models.ForeignKey(
        'CourseExam',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='schedule_entries',
    )
    project = models.ForeignKey(
        'CourseProject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='schedule_entries',
    )
    assignment_templates = models.ManyToManyField(
        'Assignment',
        blank=True,
        related_name='class_schedules',
    )
    auto_assignment = models.BooleanField(
        default=True,
        help_text='Dars vaqtida vazifani avtomatik yaratish.',
    )
    assignment_title = models.CharField(max_length=255, blank=True)
    assignment_description = models.TextField(blank=True)
    deadline_days = models.PositiveIntegerField(default=7)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('teacher', 'schedule_date', 'period')
        ordering = ('weekday', 'period', 'class_name')

    def __str__(self):
        return f'{self.get_weekday_display()} | {self.period}-dars | {self.class_name}'


class LessonProgress(models.Model):

    user = models.ForeignKey(

        User,

        on_delete=models.CASCADE

    )

    lesson = models.ForeignKey(

        Lesson,

        on_delete=models.CASCADE

    )

    completed = models.BooleanField(
        default=False
    )

    score = models.IntegerField(
        default=0
    )

    
    def __str__(self):

        return f"{self.user.username} - {self.lesson.title}"


class LessonVideoCompletion(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='lesson_video_completions',
    )
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name='video_completions',
    )
    completed_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        unique_together = (
            'user',
            'lesson',
        )


class Contact(models.Model):

    name = models.CharField(
        max_length=200
    )

    phone = models.CharField(
        max_length=50
    )

    telegram = models.CharField(
        max_length=100
    )

    message = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):

        return self.name

class LessonQuestion(models.Model):


    STATUS_CHOICES = (
        ('pending', '🟡 Kutilmoqda'),
        ('answered', '🟢 Javob berildi'),
        ('closed', '🔴 Yopildi'),
    )

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    question = models.TextField()

    reply_to = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='replies'
    )


    attachment = models.FileField(
        upload_to='question_files/',
        blank=True,
        null=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.question[:50]}"


class LessonMaterial(models.Model):
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE
    )

    title = models.CharField(
        max_length=255
    )

    file = models.FileField(
        upload_to='materials/'
    )

    def __str__(self):
        return self.title


class LessonMaterialProgress(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='lesson_material_progress',
    )
    material = models.ForeignKey(
        LessonMaterial,
        on_delete=models.CASCADE,
        related_name='reading_progress',
    )
    furthest_page = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    file_name = models.CharField(max_length=255, blank=True)
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'material')


class EBook(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to='ebooks/')
    cover = models.ImageField(
        upload_to='ebook_covers/',
        blank=True,
        null=True,
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_ebooks',
    )
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title', 'id']

    def __str__(self):
        return self.title


class Assignment(models.Model):

    ASSIGNMENT_TYPES = (

        ('text', 'Text'),

        ('code', 'Code'),

        ('file', 'File'),

    )

    LEVEL_CHOICES = (

        ('easy', '🟢 Oson'),

        ('medium', '🟡 O‘rta'),

        ('hard', '🔴 Qiyin'),

    )

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE
    )

    title = models.CharField(
        max_length=255
    )

    description = models.TextField()

    assignment_type = models.CharField(
        max_length=20,
        choices=ASSIGNMENT_TYPES,
        default='text'
    )

    score = models.IntegerField(
        default=5
    )

    level = models.CharField(
        max_length=20,
        choices=LEVEL_CHOICES,
        default='easy'
    )

    target_class_name = models.CharField(
        max_length=100,
        blank=True,
        default='',
        help_text='Bo‘sh bo‘lsa barcha sinflarga beriladi.',
    )

    available_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    deadline = models.DateTimeField(
        null=True,
        blank=True,
    )

    schedule = models.ForeignKey(
        'ClassSchedule',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assignments',
    )

    schedule_template = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scheduled_assignments',
    )

    scheduled_for = models.DateField(
        null=True,
        blank=True,
    )

    def __str__(self):
        return self.title


class AssignmentSubmission(models.Model):


    assignment = models.ForeignKey(
        Assignment,
        on_delete=models.CASCADE
    )

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    attempt_number = models.PositiveSmallIntegerField(
        default=1,
    )

    message = models.TextField(
        blank=True,
        null=True
    )

    attachment = models.FileField(
        upload_to='assignment_files/',
        blank=True,
        null=True
    )

    score = models.IntegerField(
        default=0
    )

    ai_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    unadjusted_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    ai_feedback = models.TextField(
        blank=True,
        default="",
    )

    teacher_comment = models.TextField(
        blank=True,
        default="",
    )

    ai_resources = models.JSONField(
        default=list,
        blank=True,
    )

    ai_graded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    STATUS_CHOICES = (


        ('pending', '🟡 Kutilmoqda'),

        ('checked', '🟢 Tekshirildi'),


    )

    status = models.CharField(


        max_length = 20,

    choices = STATUS_CHOICES,

    default = 'pending'


    )




    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.student.username} - {self.assignment.title}"

    @property
    def attempt_penalty_percent(self):
        return {2: 20, 3: 40}.get(self.attempt_number, 0)

    compiler_image = models.ImageField(
        upload_to='compiler_results/',
        blank=True,
        null=True
    )


class AssignmentReply(models.Model):


    submission = models.ForeignKey(
        AssignmentSubmission,
        on_delete=models.CASCADE
    )

    mentor = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    message = models.TextField()

    score = models.IntegerField(
        default=0
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.mentor.username


class LessonAnswer(models.Model):

    question = models.ForeignKey(
        LessonQuestion,
        on_delete=models.CASCADE,
        related_name='answers'
    )

    mentor = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    answer = models.TextField()

    attachment = models.FileField(
        upload_to='answer_files/',
        blank=True,
        null=True
    )
    

    # YANGI QATOR
    reply_to = models.ForeignKey(
        LessonQuestion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reply_answers'
    )


    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.answer[:50]

class MentorNotification(models.Model):

    question = models.ForeignKey(
        LessonQuestion,
        on_delete=models.CASCADE
    )

    is_read = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )



class MentorStudent(models.Model):
    mentor = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='mentor_students'
    )

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='student_mentors'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        unique_together = (
            'mentor',
            'student'
        )

    def __str__(self):
        return f"{self.mentor.username} -> {self.student.username}"


class ChatAttachment(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    question = models.TextField()

    file = models.FileField(
        upload_to='chat_files/'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.user.username


class MentorComment(models.Model):
    mentor = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='mentor_comments'
    )

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='student_comments'
    )

    comment = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )




class Certificate(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE
    )

    certificate_id = models.CharField(
        max_length=100,
        unique=True
    )

    score = models.FloatField(
        default=0
    )

    issued_at = models.DateTimeField(
        auto_now_add=True
    )

    reward_points = models.PositiveSmallIntegerField(
        default=10,
    )

    def __str__(self):
        return self.certificate_id

    class Meta:
        unique_together = (
            'user',
            'course',
        )


class AcademicDisciplinePenalty(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='academic_discipline_penalties',
    )
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name='discipline_penalties',
    )
    penalty_points = models.PositiveSmallIntegerField(
        default=3,
    )
    reason = models.TextField(
        default='',
    )
    is_active = models.BooleanField(
        default=True,
    )
    is_dismissed = models.BooleanField(
        default=False,
    )
    first_detected_at = models.DateTimeField(
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        unique_together = (
            'user',
            'lesson',
        )

    def __str__(self):
        return f"{self.user.username} - {self.lesson.title}: -{self.penalty_points}"


class AssignmentDeadlinePenalty(models.Model):
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='assignment_deadline_penalties',
    )
    assignment = models.ForeignKey(
        Assignment,
        on_delete=models.CASCADE,
        related_name='deadline_penalties',
    )
    penalty_points = models.PositiveSmallIntegerField(
        default=3,
    )
    reason = models.TextField(
        default='Vazifa belgilangan muddatdan kech topshirildi.',
    )
    is_active = models.BooleanField(
        default=True,
    )
    is_dismissed = models.BooleanField(
        default=False,
    )
    detected_at = models.DateTimeField(
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        unique_together = (
            'student',
            'assignment',
        )

    def __str__(self):
        return f"{self.student.username} - {self.assignment.title}: -{self.penalty_points}"


class RankingRewardCampaign(models.Model):
    STATUS_CHOICES = (
        ('scheduled', 'Rejada'),
        ('active', 'Faol'),
        ('completed', 'Yakunlangan'),
        ('cancelled', 'Bekor qilingan'),
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='ranking_reward_campaigns',
    )
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='ranking_reward_campaigns',
    )
    target_class_name = models.CharField(
        max_length=100,
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='scheduled',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.course.title} - {self.target_class_name}"


class RankingRewardAward(models.Model):
    campaign = models.ForeignKey(
        RankingRewardCampaign,
        on_delete=models.CASCADE,
        related_name='awards',
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='ranking_rewards',
    )
    rank = models.PositiveSmallIntegerField()
    score = models.FloatField()
    reward_points = models.PositiveSmallIntegerField(
        default=2,
    )
    reason = models.TextField(
        default='Tanlangan davrda test va vazifalar natijalari bo‘yicha TOP 5 rag‘bati.',
    )
    awarded_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        unique_together = (
            'campaign',
            'student',
        )


class TeacherRecognitionReward(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Koordinator tasdig‘ini kutmoqda'),
        ('approved', 'Koordinator tasdiqladi'),
    )

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='recognition_rewards_given',
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='recognition_rewards_received',
    )
    class_name = models.CharField(
        max_length=100,
    )
    reward_points = models.PositiveSmallIntegerField(
        choices=((1, '1 ball'), (2, '2 ball')),
    )
    reward_type = models.CharField(
        max_length=40,
        default='teacher_recognition',
        choices=(('teacher_recognition', 'Ustoz e’tirofi'),),
    )
    reason = models.TextField(
        blank=True,
        default='',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_recognition_rewards',
    )
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return (
            f'{self.student.username}: +{self.reward_points} '
            f'({self.get_reward_type_display()})'
        )


class TeacherManualPenalty(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Mentor tasdig‘ini kutmoqda'),
        ('approved', 'Mentor tasdiqladi'),
    )

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='manual_penalties_given',
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='manual_penalties_received',
    )
    class_name = models.CharField(
        max_length=100,
    )
    reason_code = models.CharField(
        max_length=64,
        choices=TEACHER_MANUAL_PENALTY_REASON_CHOICES,
    )
    penalty_points = models.PositiveSmallIntegerField()
    details = models.TextField(
        blank=True,
        default='',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_manual_penalties',
    )
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return (
            f'{self.student.username}: -{self.penalty_points} '
            f'({self.get_reason_code_display()})'
        )



class CourseEnrollment(models.Model):

    STATUS_CHOICES = (

        ('pending', '🟡 Kutilmoqda'),

        ('approved', '🟢 Tasdiqlandi'),

        ('rejected', '🔴 Rad etildi'),

    )

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        unique_together = (
            'student',
            'course'
        )

    def __str__(self):

        return f"{self.student.username} - {self.course.title}"




class UserProfile(models.Model):
    ROLE_CHOICES = (
        ('student', 'Student'),
        ('mentor', 'Mentor'),
        ('teacher', 'Teacher'),
        ('admin', 'Admin'),
    )

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='student'
    )

    telegram_chat_id = models.CharField(

        max_length=100,
        blank=True,
        null=True
    )

    telegram_token = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    dark_mode = models.BooleanField(
        default=False
    )

    profile_image = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True
    )

    class_name = models.CharField(
        max_length=100,
        blank=True,
        default=''
    )

    club_memberships = models.TextField(
        blank=True,
        default=''
    )

    def __str__(self):
        return self.user.username


class CourseExam(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='exams',
    )
    group_number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('group_number',)
        constraints = [
            models.UniqueConstraint(
                fields=('course', 'group_number'),
                name='unique_course_exam_group',
            ),
        ]

    def __str__(self):
        return f'{self.course.title} — {self.title}'


class CourseExamClassPermission(models.Model):
    exam = models.ForeignKey(
        CourseExam,
        on_delete=models.CASCADE,
        related_name='class_permissions',
    )
    class_name = models.CharField(max_length=100)
    granted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('class_name',)
        constraints = [
            models.UniqueConstraint(
                fields=('exam', 'class_name'),
                name='unique_exam_class_permission',
            ),
        ]

    def __str__(self):
        return f'{self.exam} — {self.class_name}'


class CourseExamAttempt(models.Model):
    STATUS_CHOICES = (
        ('started', 'Boshlangan'),
        ('submitted', 'Topshirilgan'),
    )

    exam = models.ForeignKey(
        CourseExam,
        on_delete=models.CASCADE,
        related_name='attempts',
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='course_exam_attempts',
    )
    question_ids = models.JSONField(default=list)
    assignment_ids = models.JSONField(default=list)
    answers = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='started',
    )
    correct_answers = models.PositiveIntegerField(default=0)
    percentage = models.FloatField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-started_at',)

    def __str__(self):
        return f'{self.student} — {self.exam}'


class CourseProject(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='projects',
    )
    group_number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    theory = models.TextField()
    description = models.TextField()
    solution = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('group_number',)
        constraints = [
            models.UniqueConstraint(
                fields=('course', 'group_number'),
                name='unique_course_project_group',
            ),
        ]

    def __str__(self):
        return f'{self.course.title} — {self.title}'


class CourseProjectClassPermission(models.Model):
    project = models.ForeignKey(
        CourseProject,
        on_delete=models.CASCADE,
        related_name='class_permissions',
    )
    class_name = models.CharField(max_length=100)
    granted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('class_name',)
        constraints = [
            models.UniqueConstraint(
                fields=('project', 'class_name'),
                name='unique_project_class_permission',
            ),
        ]

    def __str__(self):
        return f'{self.project} — {self.class_name}'


class CourseProjectSubmission(models.Model):
    STATUS_CHOICES = (
        ('pending', 'O‘qituvchi baholashi kutilmoqda'),
        ('graded', 'Baholandi'),
    )

    project = models.ForeignKey(
        CourseProject,
        on_delete=models.CASCADE,
        related_name='submissions',
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='course_project_submissions',
    )
    source_code = models.TextField()
    stdin = models.TextField(blank=True, default='')
    stdout = models.TextField(blank=True, default='')
    stderr = models.TextField(blank=True, default='')
    compile_output = models.TextField(blank=True, default='')
    compiler_status = models.CharField(max_length=100, blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
    )
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    teacher_feedback = models.TextField(blank=True, default='')
    graded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='graded_course_project_submissions',
        null=True,
        blank=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    graded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-submitted_at',)

    def __str__(self):
        return f'{self.student} — {self.project}'