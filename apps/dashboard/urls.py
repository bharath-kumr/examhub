from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.home, name='home'),
    path('my-exams/', views.teacher_exams, name='teacher_exams'),
    path('analytics/<slug:slug>/', views.exam_analytics, name='exam_analytics'),
]