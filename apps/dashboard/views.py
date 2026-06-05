from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from apps.exams.models import Exam, Attempt, Leaderboard


@login_required
def home(request):
    user = request.user
    if user.is_teacher:
        return teacher_dashboard(request)
    return student_dashboard(request)


def teacher_dashboard(request):
    user = request.user
    exams = Exam.objects.filter(teacher=user).annotate(
        attempt_count=Count('attempts', filter=Q(attempts__status='submitted'))
    )
    total_exams = exams.count()
    published_exams = exams.filter(status='published').count()
    total_attempts = Attempt.objects.filter(exam__teacher=user, status='submitted').count()
    avg_pass_rate = Attempt.objects.filter(
        exam__teacher=user, status='submitted'
    ).aggregate(pass_rate=Avg('passed'))['pass_rate'] or 0

    recent_attempts = Attempt.objects.filter(
        exam__teacher=user, status='submitted'
    ).select_related('student', 'exam').order_by('-submitted_at')[:10]

    context = {
        'exams': exams.order_by('-created_at')[:6],
        'total_exams': total_exams,
        'published_exams': published_exams,
        'total_attempts': total_attempts,
        'avg_pass_rate': round(avg_pass_rate * 100, 1),
        'recent_attempts': recent_attempts,
    }
    return render(request, 'dashboard/teacher.html', context)


def student_dashboard(request):
    user = request.user
    attempts = Attempt.objects.filter(
        student=user, status__in=['submitted', 'timed_out']
    ).select_related('exam').order_by('-submitted_at')

    total_attempts = attempts.count()
    passed_count = attempts.filter(passed=True).count()
    avg_score = attempts.aggregate(avg=Avg('percentage'))['avg'] or 0
    in_progress = Attempt.objects.filter(student=user, status='in_progress').first()
    leaderboard_entries = Leaderboard.objects.filter(student=user).select_related('exam')

    context = {
        'attempts': attempts[:6],
        'total_attempts': total_attempts,
        'passed_count': passed_count,
        'fail_count': total_attempts - passed_count,
        'avg_score': round(avg_score, 1),
        'in_progress': in_progress,
        'leaderboard_entries': leaderboard_entries,
    }
    return render(request, 'dashboard/student.html', context)


@login_required
def teacher_exams(request):
    exams = Exam.objects.filter(teacher=request.user).annotate(
        attempt_count=Count('attempts', filter=Q(attempts__status='submitted'))
    ).order_by('-created_at')
    return render(request, 'dashboard/teacher_exams.html', {'exams': exams})


@login_required
def exam_analytics(request, slug):
    exam = get_object_or_404(Exam, slug=slug, teacher=request.user)
    attempts = Attempt.objects.filter(exam=exam, status='submitted')
    total = attempts.count()
    passed = attempts.filter(passed=True).count()
    avg_pct = attempts.aggregate(avg=Avg('percentage'))['avg'] or 0

    score_distribution = {
        '0-20': attempts.filter(percentage__lte=20).count(),
        '21-40': attempts.filter(percentage__gt=20, percentage__lte=40).count(),
        '41-60': attempts.filter(percentage__gt=40, percentage__lte=60).count(),
        '61-80': attempts.filter(percentage__gt=60, percentage__lte=80).count(),
        '81-100': attempts.filter(percentage__gt=80).count(),
    }

    return render(request, 'dashboard/exam_analytics.html', {
        'exam': exam,
        'total': total,
        'passed': passed,
        'failed': total - passed,
        'avg_pct': round(avg_pct, 1),
        'pass_rate': round(passed / total * 100, 1) if total else 0,
        'score_distribution': score_distribution,
        'recent_attempts': attempts.select_related('student').order_by('-submitted_at')[:20],
    })