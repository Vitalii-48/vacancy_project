from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("telegram/", views.telegram_connect, name="telegram_connect"),
    path("telegram/unlink/", views.telegram_unlink, name="telegram_unlink"),
]