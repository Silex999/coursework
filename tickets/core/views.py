import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .api_client import call
from .models import Role, Ticket


def user_role(user):
    return user.profile.role


def allow(*roles):
    def decorator(view):
        @login_required
        def wrapped(request, *args, **kwargs):
            role = user_role(request.user)
            if role not in roles and role != Role.DIRECTOR:
                messages.error(request, "Эта страница недоступна для вашей роли.")
                return redirect("dashboard")
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


def token_ok(request):
    return request.headers.get("X-Api-Token") == settings.API_TOKEN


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


@login_required
def dashboard(request):
    open_tickets = Ticket.objects.exclude(status=Ticket.Status.DONE)
    return render(
        request,
        "dashboard.html",
        {
            "role_label": request.user.profile.get_role_display(),
            "open_count": open_tickets.count(),
            "open_tickets": open_tickets[:8],
        },
    )


@login_required
def tickets(request):
    return render(request, "tickets.html", {"tickets": Ticket.objects.all()})


@allow(Role.DISPATCHER, Role.DIRECTOR)
def ticket_add(request):
    houses, error = call(settings.BILLING_API, "/api/houses/")
    accounts = []
    for house in houses or []:
        for premise in house.get("premises", []):
            accounts.append(
                {
                    "number": premise["account_number"],
                    "label": f"{premise['account_number']} - {house['address']}, пом. {premise['number']}",
                    "address": f"{house['address']}, пом. {premise['number']}",
                    "owner_name": premise["owner_name"],
                }
            )
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        account_number = request.POST.get("account_number", "").strip()
        address = request.POST.get("address", "").strip()
        chosen = next((item for item in accounts if item["number"] == account_number), None)
        if chosen:
            address = chosen["address"]
        if not text or not address:
            messages.error(request, "Укажите адрес и опишите неисправность.")
            return redirect("ticket_add")
        priority = request.POST.get("priority") or Ticket.Priority.NORMAL
        ticket = Ticket.objects.create(
            account_number=account_number,
            address=address,
            author_name=(chosen or {}).get("owner_name") or request.user.profile.full_name,
            text=text,
            priority=priority,
            status=Ticket.Status.PROGRESS if priority == Ticket.Priority.ACCIDENT else Ticket.Status.NEW,
        )
        messages.success(request, "Заявка записана в журнал.")
        return redirect("ticket_detail", ticket_id=ticket.id)
    return render(request, "ticket_form.html", {"accounts": accounts, "billing_error": error})


@login_required
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(Ticket, pk=ticket_id)
    role = user_role(request.user)
    can_manage = role in {Role.DISPATCHER, Role.MASTER, Role.DIRECTOR}
    if request.method == "POST" and can_manage:
        action = request.POST.get("action")
        if action == "plan":
            ticket.status = Ticket.Status.PLANNED
        elif action == "start":
            ticket.status = Ticket.Status.PROGRESS
            ticket.assignee = request.user
        elif action == "close":
            result = request.POST.get("result", "").strip()
            if not result:
                messages.error(request, "Запишите результат, без него заявка не закрывается.")
                return redirect("ticket_detail", ticket_id=ticket.id)
            ticket.status = Ticket.Status.DONE
            ticket.result = result
            ticket.closed_at = timezone.now()
            ticket.assignee = request.user
        ticket.save()
        messages.success(request, "Статус заявки обновлён.")
        return redirect("ticket_detail", ticket_id=ticket.id)
    return render(request, "ticket_detail.html", {"ticket": ticket, "can_manage": can_manage})


def ticket_list(account="", only_open=False):
    rows = Ticket.objects.all()
    if account:
        rows = rows.filter(account_number=account)
    if only_open:
        rows = rows.exclude(status=Ticket.Status.DONE)
    return [item.as_dict() for item in rows]


@csrf_exempt
def api_tickets(request):
    if not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    if request.method == "GET":
        return JsonResponse(
            ticket_list(request.GET.get("account", "").strip(), request.GET.get("open") == "1"),
            safe=False,
        )
    if request.method != "POST":
        return JsonResponse({"error": "Нужен метод POST."}, status=405)
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Некорректный запрос."}, status=400)
    text = str(body.get("text", "")).strip()
    address = str(body.get("address", "")).strip()
    if not text or not address:
        return JsonResponse({"error": "Нужны адрес и текст заявки."}, status=400)
    priority = body.get("priority") or Ticket.Priority.NORMAL
    if priority not in Ticket.Priority.values:
        priority = Ticket.Priority.NORMAL
    ticket = Ticket.objects.create(
        account_number=str(body.get("account_number", "")).strip(),
        address=address,
        author_name=str(body.get("author_name", "")).strip(),
        text=text,
        priority=priority,
        status=Ticket.Status.PROGRESS if priority == Ticket.Priority.ACCIDENT else Ticket.Status.NEW,
    )
    return JsonResponse(ticket.as_dict(), status=201)


@csrf_exempt
def api_ticket(request, ticket_id):
    if request.method != "GET" or not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    ticket = get_object_or_404(Ticket, pk=ticket_id)
    return JsonResponse(ticket.as_dict())
