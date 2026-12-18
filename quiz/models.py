from django.db import models
from django.conf import settings



class Quiz(models.Model):

    DURATION_MINUTES = 5

    title = models.CharField(
        max_length=255
    )

    description = models.TextField(
        blank=True
    )

    lesson = models.ForeignKey(

        "main.Lesson",

        on_delete=models.CASCADE,

        related_name="quizzes"

    )

    is_active = models.BooleanField(
        default=True
    )

    random_questions = models.BooleanField(
        default=False
    )

    show_result = models.BooleanField(
        default=True
    )

    show_correct_answers = models.BooleanField(
        default=True
    )

    passing_score = models.PositiveIntegerField(
        default=60
    )

    time_limit = models.PositiveIntegerField(
        default=5,
        help_text="Minute"
    )

    @property
    def duration_minutes(self):
        return self.DURATION_MINUTES

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:

        ordering = ["-created_at"]

    def __str__(self):

        return self.title


class Question(models.Model):

    QUESTION_TYPES = [

        ("single", "Bitta to'g'ri javob"),

        ("multiple", "Bir nechta to'g'ri javob"),

        ("true_false", "To'g'ri / Noto'g'ri"),

        ("short_text", "Qisqa matnli javob"),

        ("essay", "Yozma javob (insho)"),

        ("code", "Dasturlash kodi"),

    ]

    quiz = models.ForeignKey(

        Quiz,

        on_delete=models.CASCADE,

        related_name="questions"

    )

    title = models.TextField()

    image = models.ImageField(

        upload_to="quiz/questions/",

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

    DIFFICULTY_CHOICES = [
        ("easy", "Oson"),
        ("medium", "O'rtacha"),
        ("hard", "Qiyin"),
    ]

    difficulty = models.CharField(
        max_length=20,
        choices=DIFFICULTY_CHOICES,
        default="easy"
    )


    points = models.PositiveIntegerField(

        default=1

    )

    expected_answer = models.TextField(
        blank=True
    )

    expected_code = models.TextField(
        blank=True
    )

    max_attempts = models.PositiveIntegerField(
        default=3
    )

    allow_retry = models.BooleanField(
        default=True
    )

    order = models.PositiveIntegerField(

        default=1

    )

    is_required = models.BooleanField(

        default=True

    )

    is_active = models.BooleanField(

        default=True

    )

    created_at = models.DateTimeField(

        auto_now_add=True

    )

    class Meta:

        ordering = [

            "order"

        ]

    def __str__(self):

        return self.title[:80]


class AnswerOption(models.Model):

    question = models.ForeignKey(

        Question,

        on_delete=models.CASCADE,

        related_name="options"

    )

    text = models.TextField(

        blank=True

    )

    image = models.ImageField(

        upload_to="quiz/options/",

        blank=True,

        null=True

    )

    is_correct = models.BooleanField(

        default=False

    )

    order = models.PositiveIntegerField(

        default=1

    )

    created_at = models.DateTimeField(

        auto_now_add=True

    )

    class Meta:

        ordering = [

            "order"

        ]

    def __str__(self):

        if self.text:

            return self.text[:60]

        return f"Option {self.id}"

class QuizAttempt(models.Model):

    STATUS_CHOICES = [

        ("started", "Started"),

        ("submitted", "Submitted"),

        ("timeout", "Timeout"),

        ("cancelled", "Cancelled"),

    ]

    user = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.CASCADE,

        related_name="quiz_attempts"

    )

    quiz = models.ForeignKey(

        Quiz,

        on_delete=models.CASCADE,

        related_name="attempts"

    )

    attempt_number = models.PositiveIntegerField(
        default=1
    )

    status = models.CharField(

        max_length=20,

        choices=STATUS_CHOICES,

        default="started"

    )

    started_at = models.DateTimeField(
        auto_now_add=True
    )

    finished_at = models.DateTimeField(

        blank=True,

        null=True

    )

    remaining_seconds = models.PositiveIntegerField(
        default=0
    )

    score = models.FloatField(
        default=0
    )

    percentage = models.FloatField(
        default=0
    )

    penalty_percent = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    is_passed = models.BooleanField(
        default=False
    )

    class Meta:

        ordering = [

            "-started_at"

        ]

    def __str__(self):

        return f"{self.user} - {self.quiz} - Attempt {self.attempt_number}"



class StudentAnswer(models.Model):

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
        null=True,
        blank=True,
    )

    question = models.ForeignKey(

        Question,

        on_delete=models.CASCADE

    )

    # ⭐ YANGI MAYDON (SHU YERGA QO'YING)
    selected_option = models.ForeignKey(
        AnswerOption,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_answers"
    )


    text_answer = models.TextField(

        blank=True

    )

    code_answer = models.TextField(

        blank=True

    )

    is_correct = models.BooleanField(

        default=False

    )

    score = models.FloatField(

        default=0

    )

    answered_at = models.DateTimeField(

        auto_now_add=True

    )

    def __str__(self):
        if self.attempt:
            return f"{self.attempt.user.username} - Q{self.question.id}"

        return f"Q{self.question.id}"



class StudentSelectedOption(models.Model):

    answer = models.ForeignKey(

        StudentAnswer,

        on_delete=models.CASCADE,

        related_name="selected_options"

    )

    option = models.ForeignKey(

        AnswerOption,

        on_delete=models.CASCADE

    )

    class Meta:

        unique_together = (

            "answer",

            "option"

        )

    def __str__(self):

        return f"{self.answer.id} -> {self.option.id}"












