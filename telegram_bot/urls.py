from django.urls import path

from . import views, webhook

# Included under /telegram/. The webhook address stays /telegram/webhook/:
# Telegram already knows it.
urlpatterns = [
    path("", views.telegram_connect, name="telegram_connect"),
    path("unlink/", views.telegram_unlink, name="telegram_unlink"),
    path("webhook/", webhook.telegram_webhook, name="telegram_webhook"),
]
