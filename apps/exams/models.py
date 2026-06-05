from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from apps.accounts.models import User
import uuid


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=7, default='#4f46e5')
    icon = models.CharField(max_length=50, default='book')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Exam(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'
        ARCHIVED = 'archived', 'Archived'

    class DifficultyLevel(models.TextChoices):
        EASY = 'easy', 'Easy'
        MEDIUM = 'medium', 'Medium'
        HARD = 'hard', 'Hard'

    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='exams')
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_exams')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    difficulty = models.CharField(max_length=10, choices=DifficultyLevel.choices, default=DifficultyLevel.MEDIUM)
    duration_minutes = models.PositiveIntegerField(default=30)
    pass_percentage = models.PositiveIntegerField(
        default=60,
        validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    max_attempts = models.PositiveIntegerField(default=1)
    shuffle_questions = models.BooleanField(default=False)
    shuffle_choices = models.BooleanField(default=False)
    show_result_immediately = models.BooleanField(default=True)
    show_correct_answers = models.BooleanField(default=True)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Exam.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def total_questions(self):
        return self.questions.count()

    @property
    def total_marks(self):
        return sum(q.marks for q in self.questions.all())

    @property
    def is_available(self):
        now = timezone.now()
        if self.status != self.Status.PUBLISHED:
            return False
        if self.start_date and now < self.start_date:
            return False
        if self.end_date and now > self.end_date:
            return False
        return True

    def get_student_attempts(self, student):
        return self.attempts.filter(student=student)

    def can_student_attempt(self, student):
        if not self.is_available:
            return False
        if self.max_attempts == 0:
            return True
        return self.get_student_attempts(student).count() < self.max_attempts


class Question(models.Model):
    class QuestionType(models.TextChoices):
        MCQ = 'mcq', 'Multiple Choice (Single)'
        MULTI = 'multi', 'Multiple Choice (Multiple)'
        TRUE_FALSE = 'tf', 'True / False'

    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    question_type = models.CharField(max_length=10, choices=QuestionType.choices, default=QuestionType.MCQ)
    marks = models.PositiveIntegerField(default=1)
    explanation = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"Q{self.order}: {self.text[:60]}"

    @property
    def correct_choices(self):
        return self.choices.filter(is_correct=True)


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"{'✓' if self.is_correct else '✗'} {self.text[:50]}"


class Attempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = 'in_progress', 'In Progress'
        SUBMITTED = 'submitted', 'Submitted'
        TIMED_OUT = 'timed_out', 'Timed Out'

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='attempts')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='attempts')
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.IN_PROGRESS)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    total_marks = models.PositiveIntegerField(default=0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    passed = models.BooleanField(default=False)

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"{self.student.username} - {self.exam.title} ({self.status})"

    @property
    def time_remaining_seconds(self):
        if self.status != self.Status.IN_PROGRESS:
            return 0
        elapsed = (timezone.now() - self.started_at).seconds
        limit = self.exam.duration_minutes * 60
        return max(0, limit - elapsed)

    @property
    def time_taken_seconds(self):
        if self.submitted_at:
            return (self.submitted_at - self.started_at).seconds
        return None

    def calculate_score(self):
        total = 0
        earned = 0
        for question in self.exam.questions.all():
            total += question.marks
            answer = self.answers.filter(question=question).first()
            if answer and answer.is_correct:
                earned += question.marks
        self.total_marks = total
        self.score = earned
        self.percentage = (earned / total * 100) if total > 0 else 0
        self.passed = self.percentage >= self.exam.pass_percentage
        self.save()
        return earned


class Answer(models.Model):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_choices = models.ManyToManyField(Choice, blank=True)
    is_correct = models.BooleanField(default=False)

    class Meta:
        unique_together = ('attempt', 'question')

    def check_correctness(self):
        question = self.question
        selected = set(self.selected_choices.values_list('id', flat=True))
        correct = set(question.correct_choices.values_list('id', flat=True))
        self.is_correct = selected == correct
        self.save()
        return self.is_correct


class Leaderboard(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='leaderboard_entries')
    student = models.ForeignKey(User, on_delete=models.CASCADE)
    best_score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    best_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    attempts_count = models.PositiveIntegerField(default=0)
    last_attempted = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('exam', 'student')
        ordering = ['-best_percentage', '-best_score']

    def __str__(self):
        return f"{self.student.username} - {self.exam.title}: {self.best_percentage}%"