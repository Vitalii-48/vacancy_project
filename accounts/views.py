from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .exceptions import LinkError
from .queries import is_telegram_linked
from .services import create_link_token, unlink_telegram


from .forms import RegisterForm


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")

    return render(request, "accounts/register.html", {"form": form})


@login_required  # only logged-in users, a guest goes to the login page
@never_cache  # the page can contain a token, so the browser must not store it
def telegram_connect(request):
    link_url = None

    # Creating a token changes data, so only POST is allowed to do it.
    if request.method == "POST":
        try:
            token = create_link_token(request.user)
        except LinkError as e:
            # The text is written by us, so it is safe to show.
            messages.error(request, str(e))
        else:
            link_url = f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start={token}"

    return render(request, "accounts/telegram.html", {
        "is_linked": is_telegram_linked(request.user),
        "link_url": link_url,
    })


@login_required
@require_POST  # unlinking changes data, so only POST is allowed
def telegram_unlink(request):
    try:
        unlink_telegram(request.user)
    except LinkError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, "Telegram відключено.")
    return redirect("telegram_connect")