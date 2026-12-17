from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .api_client import call


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username", ""), password=request.POST.get("password", ""))
        if user is None or not hasattr(user, "profile"):
            messages.error(request, "Неверный логин или пароль.")
        else:
            login(request, user)
            return redirect("dashboard")
    return render(request, "login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


def account_number(user):
    return user.profile.account_number


@login_required
def dashboard(request):
    number = account_number(request.user)
    account, billing_error = call(settings.BILLING_API, f"/api/accounts/{number}/")
    tickets, ticket_error = call(settings.TICKETS_API, f"/api/tickets/?account={number}")
    return render(
        request,
        "dashboard.html",
        {
            "account": account,
            "billing_error": billing_error,
            "tickets": tickets or [],
            "ticket_error": ticket_error,
        },
    )


@login_required
def reading_add(request):
    number = account_number(request.user)
    services, error = call(settings.BILLING_API, "/api/services/")
    if request.method == "POST":
        try:
            value = Decimal(request.POST.get("value", "").replace(",", "."))
        except InvalidOperation:
            messages.error(request, "Объём указан неверно.")
            return redirect("reading_add")
        payload, post_error = call(
            settings.BILLING_API,
            "/api/readings/",
            "POST",
            {
                "account_number": number,
                "service_code": request.POST.get("service_code") or "water",
                "value": str(value),
                "source": "cabinet",
            },
        )
        if post_error:
            messages.error(request, post_error)
            return redirect("reading_add")
        messages.success(request, "Показание передано в расчёт.")
        return redirect("dashboard")
    return render(request, "reading_form.html", {"services": services or [], "billing_error": error, "account_number": number})


@login_required
def ticket_add(request):
    number = account_number(request.user)
    account, error = call(settings.BILLING_API, f"/api/accounts/{number}/")
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        if not text:
            messages.error(request, "Опишите неисправность.")
            return redirect("ticket_add")
        if account is None:
            messages.error(request, error or "Расчёт не ответил, адрес заявки неизвестен.")
            return redirect("ticket_add")
        payload, post_error = call(
            settings.TICKETS_API,
            "/api/tickets/",
            "POST",
            {
                "account_number": number,
                "address": account["address"],
                "author_name": request.user.profile.full_name,
                "text": text,
                "priority": request.POST.get("priority") or "normal",
            },
        )
        if post_error:
            messages.error(request, post_error)
            return redirect("ticket_add")
        messages.success(request, "Заявка передана в журнал.")
        return redirect("ticket_detail", ticket_id=payload["id"])
    return render(request, "ticket_form.html", {"account": account, "billing_error": error})


@login_required
def ticket_detail(request, ticket_id):
    ticket, error = call(settings.TICKETS_API, f"/api/tickets/{ticket_id}/")
    if ticket and ticket.get("account_number") != account_number(request.user):
        messages.error(request, "Эта заявка относится к другому счёту.")
        return redirect("dashboard")
    return render(request, "ticket_detail.html", {"ticket": ticket, "ticket_error": error})
