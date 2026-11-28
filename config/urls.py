from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from main.views.question_views import serve_media

urlpatterns = [
    # Django admin
    path('admin/', admin.site.urls),

    # Asosiy sahifalar (bosh sahifa, kurslar, darslar, chatbot, sertifikat va h.k.)
    path('', include('main.urls.core_urls')),

    # Autentifikatsiya (register, login, logout, profile)
    path('', include('main.urls.auth_urls')),

    # Admin panel
    path('', include('main.urls.admin_urls')),

    # Mentor panel
    path('', include('main.urls.mentor_urls')),

    # Teacher panel
    path('', include('main.urls.teacher_urls')),

    # Student panel
    path('', include('main.urls.student_urls')),

    # Quiz app
    path('quiz/', include('quiz.urls')),
]

# Media fayllar uchun
urlpatterns += [
    path('media/<path:path>', serve_media, name='serve_media'),
]
