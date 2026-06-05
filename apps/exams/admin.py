from django.contrib import admin
from .models import Category, Exam, Question, Choice, Attempt, Answer, Leaderboard


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'color')
    prepopulated_fields = {'slug': ('name',)}


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 4


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    show_change_link = True


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('text', 'exam', 'question_type', 'marks', 'order')
    list_filter = ('question_type', 'exam')
    inlines = [ChoiceInline]


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('title', 'teacher', 'category', 'status', 'difficulty', 'duration_minutes', 'created_at')
    list_filter = ('status', 'difficulty', 'category')
    search_fields = ('title', 'teacher__username')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [QuestionInline]


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ('question', 'is_correct')


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'status', 'score', 'percentage', 'passed', 'started_at')
    list_filter = ('status', 'passed')
    readonly_fields = ('uid', 'started_at', 'score', 'percentage', 'passed')
    inlines = [AnswerInline]


@admin.register(Leaderboard)
class LeaderboardAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'best_percentage', 'attempts_count', 'last_attempted')
    ordering = ('-best_percentage',)