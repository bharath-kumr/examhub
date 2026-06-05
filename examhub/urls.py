from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', RedirectView.as_view(pattern_name='dashboard:home'), name='home'),
    path('accounts/', include('apps.accounts.urls', namespace='accounts')),
    path('exams/', include('apps.exams.urls', namespace='exams')),
    path('dashboard/', include('apps.dashboard.urls', namespace='dashboard')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = 'ExamHub Administration'
admin.site.site_title = 'ExamHub Admin'
admin.site.index_title = 'Welcome to ExamHub Admin'