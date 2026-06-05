from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse, Http404
from django.views.decorators.http import require_POST
from django.db import transaction
import json

from .models import Exam, Question, Choice, Attempt, Answer, Category, Leaderboard
from .forms import ExamForm, QuestionForm, ChoiceFormSet


def teacher_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_teacher:
            messages.error(request, 'Only teachers can access this.')
            return redirect('dashboard:home')
        return view_func(request, *args, **kwargs)
    return wrapper


def student_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_student:
            messages.error(request, 'Only students can access this.')
            return redirect('dashboard:home')
        return view_func(request, *args, **kwargs)
    return wrapper


@login_required
def exam_list(request):
    exams = Exam.objects.filter(status='published').select_related('teacher', 'category')
    categories = Category.objects.all()

    category_filter = request.GET.get('category')
    difficulty_filter = request.GET.get('difficulty')
    search = request.GET.get('q')

    if category_filter:
        exams = exams.filter(category__slug=category_filter)
    if difficulty_filter:
        exams = exams.filter(difficulty=difficulty_filter)
    if search:
        exams = exams.filter(title__icontains=search)

    exam_data = []
    for exam in exams:
        attempts = exam.get_student_attempts(request.user) if request.user.is_student else None
        exam_data.append({
            'exam': exam,
            'attempts_count': attempts.count() if attempts else 0,
            'can_attempt': exam.can_student_attempt(request.user) if request.user.is_student else False,
            'best_attempt': attempts.filter(status='submitted').order_by('-percentage').first() if attempts else None,
        })

    return render(request, 'exams/exam_list.html', {
        'exam_data': exam_data,
        'categories': categories,
        'selected_category': category_filter,
        'selected_difficulty': difficulty_filter,
        'search_query': search,
    })


@login_required
def exam_detail(request, slug):
    exam = get_object_or_404(Exam, slug=slug, status='published')
    attempts = exam.get_student_attempts(request.user) if request.user.is_student else None
    can_attempt = exam.can_student_attempt(request.user) if request.user.is_student else False
    leaderboard = Leaderboard.objects.filter(exam=exam).select_related('student')[:10]

    return render(request, 'exams/exam_detail.html', {
        'exam': exam,
        'attempts': attempts,
        'can_attempt': can_attempt,
        'leaderboard': leaderboard,
    })


@teacher_required
def exam_create(request):
    if request.method == 'POST':
        form = ExamForm(request.POST)
        if form.is_valid():
            exam = form.save(commit=False)
            exam.teacher = request.user
            exam.save()
            messages.success(request, f'Exam "{exam.title}" created! Now add questions.')
            return redirect('exams:question_list', slug=exam.slug)
    else:
        form = ExamForm()
    return render(request, 'exams/exam_form.html', {'form': form, 'action': 'Create'})


@teacher_required
def exam_edit(request, slug):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    if request.method == 'POST':
        form = ExamForm(request.POST, instance=exam)
        if form.is_valid():
            form.save()
            messages.success(request, 'Exam updated successfully!')
            return redirect('exams:question_list', slug=exam.slug)
    else:
        form = ExamForm(instance=exam)
    return render(request, 'exams/exam_form.html', {'form': form, 'exam': exam, 'action': 'Edit'})


@teacher_required
def exam_delete(request, slug):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    if request.method == 'POST':
        title = exam.title
        exam.delete()
        messages.success(request, f'Exam "{title}" deleted.')
        return redirect('dashboard:teacher_exams')
    return render(request, 'exams/exam_confirm_delete.html', {'exam': exam})


@teacher_required
def question_list(request, slug):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    questions = exam.questions.prefetch_related('choices').all()
    return render(request, 'exams/question_list.html', {'exam': exam, 'questions': questions})


@teacher_required
def question_create(request, slug):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.exam = exam
            question.order = exam.questions.count() + 1
            question.save()
            formset = ChoiceFormSet(request.POST, instance=question)
            if formset.is_valid():
                formset.save()
                messages.success(request, 'Question added!')
                if 'add_another' in request.POST:
                    return redirect('exams:question_create', slug=slug)
                return redirect('exams:question_list', slug=slug)
        else:
            formset = ChoiceFormSet(request.POST)
    else:
        form = QuestionForm()
        formset = ChoiceFormSet()
    return render(request, 'exams/question_form.html', {
        'form': form, 'formset': formset, 'exam': exam, 'action': 'Add'
    })


@teacher_required
def question_edit(request, slug, pk):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    question = get_object_or_404(Question, pk=pk, exam=exam)
    if request.method == 'POST':
        form = QuestionForm(request.POST, instance=question)
        formset = ChoiceFormSet(request.POST, instance=question)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, 'Question updated!')
            return redirect('exams:question_list', slug=slug)
    else:
        form = QuestionForm(instance=question)
        formset = ChoiceFormSet(instance=question)
    return render(request, 'exams/question_form.html', {
        'form': form, 'formset': formset, 'exam': exam, 'question': question, 'action': 'Edit'
    })


@teacher_required
def question_delete(request, slug, pk):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    question = get_object_or_404(Question, pk=pk, exam=exam)
    if request.method == 'POST':
        question.delete()
        messages.success(request, 'Question deleted.')
    return redirect('exams:question_list', slug=slug)


@student_required
def start_exam(request, slug):
    exam = get_object_or_404(Exam, slug=slug, status='published')

    if not exam.can_student_attempt(request.user):
        messages.error(request, 'You cannot attempt this exam.')
        return redirect('exams:exam_detail', slug=slug)

    existing = Attempt.objects.filter(
        exam=exam, student=request.user, status='in_progress'
    ).first()

    if existing:
        if existing.time_remaining_seconds > 0:
            return redirect('exams:take_exam', attempt_uid=existing.uid)
        else:
            existing.status = Attempt.Status.TIMED_OUT
            existing.submitted_at = timezone.now()
            existing.calculate_score()
            existing.save()

    if request.method == 'POST':
        attempt = Attempt.objects.create(exam=exam, student=request.user)
        return redirect('exams:take_exam', attempt_uid=attempt.uid)

    return render(request, 'exams/start_exam.html', {'exam': exam})


@student_required
def take_exam(request, attempt_uid):
    attempt = get_object_or_404(Attempt, uid=attempt_uid, student=request.user)

    if attempt.status != Attempt.Status.IN_PROGRESS:
        return redirect('exams:exam_result', attempt_uid=attempt_uid)

    if attempt.time_remaining_seconds <= 0:
        with transaction.atomic():
            attempt.status = Attempt.Status.TIMED_OUT
            attempt.submitted_at = timezone.now()
            attempt.calculate_score()
            _update_leaderboard(attempt)
        messages.warning(request, 'Time is up! Your exam was auto-submitted.')
        return redirect('exams:exam_result', attempt_uid=attempt_uid)

    exam = attempt.exam
    questions = list(exam.questions.prefetch_related('choices').all())

    if exam.shuffle_questions:
        import random
        random.shuffle(questions)

    existing_answers = {
        a.question_id: list(a.selected_choices.values_list('id', flat=True))
        for a in attempt.answers.prefetch_related('selected_choices').all()
    }

    return render(request, 'exams/take_exam.html', {
        'attempt': attempt,
        'exam': exam,
        'questions': questions,
        'existing_answers': json.dumps(existing_answers),
        'time_remaining': attempt.time_remaining_seconds,
    })


@student_required
@require_POST
def save_answer(request, attempt_uid):
    attempt = get_object_or_404(Attempt, uid=attempt_uid, student=request.user, status='in_progress')

    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        choice_ids = data.get('choice_ids', [])

        question = get_object_or_404(Question, id=question_id, exam=attempt.exam)
        answer, _ = Answer.objects.get_or_create(attempt=attempt, question=question)
        answer.selected_choices.set(choice_ids)
        answer.check_correctness()

        return JsonResponse({'status': 'saved'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@student_required
@require_POST
def submit_exam(request, attempt_uid):
    attempt = get_object_or_404(Attempt, uid=attempt_uid, student=request.user, status='in_progress')

    with transaction.atomic():
        attempt.status = Attempt.Status.SUBMITTED
        attempt.submitted_at = timezone.now()
        attempt.calculate_score()
        _update_leaderboard(attempt)

    messages.success(request, 'Exam submitted successfully!')
    return redirect('exams:exam_result', attempt_uid=attempt_uid)


@login_required
def exam_result(request, attempt_uid):
    attempt = get_object_or_404(Attempt, uid=attempt_uid)

    if request.user != attempt.student and request.user != attempt.exam.teacher:
        raise Http404

    if attempt.status == Attempt.Status.IN_PROGRESS:
        return redirect('exams:take_exam', attempt_uid=attempt_uid)

    answers = attempt.answers.select_related('question').prefetch_related(
        'selected_choices', 'question__choices'
    ).all()

    return render(request, 'exams/exam_result.html', {
        'attempt': attempt,
        'answers': answers,
        'exam': attempt.exam,
    })


def _update_leaderboard(attempt):
    entry, created = Leaderboard.objects.get_or_create(
        exam=attempt.exam,
        student=attempt.student,
        defaults={
            'best_score': attempt.score,
            'best_percentage': attempt.percentage,
            'attempts_count': 1,
        }
    )
    if not created:
        entry.attempts_count += 1
        if attempt.percentage > entry.best_percentage:
            entry.best_score = attempt.score
            entry.best_percentage = attempt.percentage
        entry.save()