from django.urls import path
from main.views.auth_views import (
    register_view,
    login_view,
    logout_view,
    profile_view,
    user_profile_edit,
)

urlpatterns = [
    path('register/', register_view, name='register'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('profile/', profile_view, name='profile'),
    path('profile/edit/', user_profile_edit, name='user_profile_edit'),
    path('profile/edit/', user_profile_edit, name='mentor_profile_edit'),
]
