from django.urls import path
from . import views

app_name = 'exams'

urlpatterns = [
    path('', views.exam_list, name='exam_list'),
    path('create/new/', views.exam_create, name='exam_create'),
    path('<slug:slug>/', views.exam_detail, name='exam_detail'),
    path('<slug:slug>/edit/', views.exam_edit, name='exam_edit'),
    path('<slug:slug>/delete/', views.exam_delete, name='exam_delete'),
    path('<slug:slug>/questions/', views.question_list, name='question_list'),
    path('<slug:slug>/questions/add/', views.question_create, name='question_create'),
    path('<slug:slug>/questions/<int:pk>/edit/', views.question_edit, name='question_edit'),
    path('<slug:slug>/questions/<int:pk>/delete/', views.question_delete, name='question_delete'),
    path('<slug:slug>/start/', views.start_exam, name='start_exam'),
    path('attempt/<uuid:attempt_uid>/take/', views.take_exam, name='take_exam'),
    path('attempt/<uuid:attempt_uid>/save-answer/', views.save_answer, name='save_answer'),
    path('attempt/<uuid:attempt_uid>/submit/', views.submit_exam, name='submit_exam'),
    path('attempt/<uuid:attempt_uid>/result/', views.exam_result, name='exam_result'),
]