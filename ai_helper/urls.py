from django.urls import path

from . import views

urlpatterns = [
    path("vacancies/<int:vacancy_id>/ai/", views.ai_analyze, name="ai_analyze"),
]
