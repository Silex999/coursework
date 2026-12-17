import json
from datetime import date
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .api_client import call
from .models import Charge, Claim, House, Payment, PersonalAccount, Premise, Reading, Role, Service
from .services import current_period, run_billing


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


def account_payload(account):
    balance = account.balance()
    return {
        "number": account.number,
        "owner_name": account.owner_name,
        "address": str(account.premise),
        "area": str(account.premise.area),
        "balance": str(balance),
    }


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
    accounts = PersonalAccount.objects.select_related("premise__house")
    debt = [{"account": item, "balance": item.balance()} for item in accounts if item.balance() > 0]
    open_tickets, ticket_error = call(settings.TICKETS_API, "/api/tickets/?open=1")
    return render(
        request,
        "dashboard.html",
        {
            "role_label": request.user.profile.get_role_display(),
            "houses": House.objects.count(),
            "debt_count": len(debt),
            "debt_accounts": debt[:8],
            "period": current_period(),
            "open_tickets": open_tickets or [],
            "ticket_error": ticket_error,
        },
    )


@allow(Role.OFFICE, Role.DIRECTOR, Role.CALCULATOR)
def houses(request):
    if request.method == "POST" and user_role(request.user) in {Role.OFFICE, Role.DIRECTOR}:
        address = request.POST.get("address", "").strip()
        if address:
            House.objects.get_or_create(address=address)
            messages.success(request, "Дом добавлен.")
        return redirect("houses")
    return render(request, "houses.html", {"houses": House.objects.all()})


@allow(Role.OFFICE, Role.DIRECTOR)
def premise_add(request, house_id):
    house = get_object_or_404(House, pk=house_id)
    if request.method == "POST":
        number = request.POST.get("number", "").strip()
        area = request.POST.get("area", "").replace(",", ".")
        owner = request.POST.get("owner_name", "").strip()
        account_number = request.POST.get("account_number", "").strip()
        try:
            area_value = Decimal(area)
        except InvalidOperation:
            messages.error(request, "Площадь указана неверно.")
            return redirect("premise_add", house_id=house.id)
        if not (number and owner and account_number):
            messages.error(request, "Заполните номер помещения, плательщика и лицевой счёт.")
            return redirect("premise_add", house_id=house.id)
        premise = Premise.objects.create(house=house, number=number, area=area_value)
        PersonalAccount.objects.create(number=account_number, premise=premise, owner_name=owner)
        messages.success(request, "Помещение и лицевой счёт открыты.")
        return redirect("houses")
    return render(request, "premise_form.html", {"house": house})


@allow(Role.OFFICE, Role.CALCULATOR, Role.LAWYER, Role.DIRECTOR)
def accounts(request):
    rows = []
    for account in PersonalAccount.objects.select_related("premise__house"):
        rows.append({"account": account, "balance": account.balance()})
    return render(request, "accounts.html", {"rows": rows})


@login_required
def account_detail(request, account_id):
    account = get_object_or_404(PersonalAccount.objects.select_related("premise__house"), pk=account_id)
    return render(
        request,
        "account_detail.html",
        {
            "account": account,
            "balance": account.balance(),
            "charges": account.charges.select_related("service"),
            "payments": account.payments.all(),
            "readings": account.readings.select_related("service"),
        },
    )


@allow(Role.OFFICE, Role.CALCULATOR, Role.DIRECTOR)
def reading_add(request):
    accounts = PersonalAccount.objects.all()
    if request.method == "POST":
        account = get_object_or_404(accounts, pk=request.POST.get("account"))
        service = get_object_or_404(Service, pk=request.POST.get("service"))
        try:
            value = Decimal(request.POST.get("value", "").replace(",", "."))
        except InvalidOperation:
            messages.error(request, "Объём указан неверно.")
            return redirect("reading_add")
        Reading.objects.update_or_create(
            account=account,
            service=service,
            period=current_period(),
            defaults={"value": value, "source": Reading.Source.OFFICE},
        )
        messages.success(request, "Показание записано в расчёт.")
        return redirect("account_detail", account_id=account.id)
    return render(
        request,
        "reading_form.html",
        {"accounts": accounts, "services": Service.objects.all(), "period": current_period()},
    )


@allow(Role.CALCULATOR, Role.DIRECTOR)
def billing(request):
    period = current_period()
    if request.method == "POST":
        created = run_billing(period)
        messages.success(request, f"Начисления сформированы. Новых строк: {created}.")
        return redirect("billing")
    charges = Charge.objects.filter(period=period).select_related("account", "service")
    return render(request, "billing.html", {"period": period, "charges": charges})


@allow(Role.CALCULATOR, Role.OFFICE, Role.DIRECTOR)
def payment_add(request):
    if request.method == "POST":
        account = get_object_or_404(PersonalAccount, pk=request.POST.get("account"))
        try:
            amount = Decimal(request.POST.get("amount", "").replace(",", "."))
        except InvalidOperation:
            messages.error(request, "Сумма указана неверно.")
            return redirect("payment_add")
        paid_raw = request.POST.get("paid_on") or timezone.localdate().isoformat()
        Payment.objects.create(account=account, amount=amount, paid_on=date.fromisoformat(paid_raw), note="Реестр банка")
        messages.success(request, "Оплата разнесена на лицевой счёт.")
        return redirect("account_detail", account_id=account.id)
    return render(
        request,
        "payment_form.html",
        {"accounts": PersonalAccount.objects.all(), "today": timezone.localdate()},
    )


@allow(Role.LAWYER, Role.DIRECTOR, Role.CALCULATOR)
def claims(request):
    debts = []
    for account in PersonalAccount.objects.select_related("premise__house"):
        balance = account.balance()
        if balance > 0:
            debts.append({"account": account, "balance": balance})
    return render(request, "claims.html", {"claims": Claim.objects.select_related("account"), "debts": debts})


@allow(Role.LAWYER, Role.DIRECTOR)
@require_POST
def claim_send(request, account_id):
    account = get_object_or_404(PersonalAccount, pk=account_id)
    balance = account.balance()
    if balance <= 0:
        messages.error(request, "На счёте нет долга.")
        return redirect("claims")
    Claim.objects.create(account=account, amount=balance, status=Claim.Status.SENT)
    messages.success(request, "Претензия направлена жителю по сальдо лицевого счёта.")
    return redirect("claims")


@allow(Role.LAWYER, Role.DIRECTOR)
@require_POST
def claim_court(request, claim_id):
    claim = get_object_or_404(Claim, pk=claim_id)
    if claim.account.balance() <= 0:
        claim.status = Claim.Status.PAID
        claim.save()
        messages.success(request, "Долг погашен, в суд материалы не передаются.")
    else:
        claim.status = Claim.Status.COURT
        claim.save()
        messages.success(request, "Материалы переданы в суд.")
    return redirect("claims")


@csrf_exempt
def api_houses(request):
    if request.method != "GET" or not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    houses = []
    for house in House.objects.all():
        premises = []
        for premise in house.premises.all():
            for account in premise.accounts.all():
                premises.append(
                    {
                        "number": premise.number,
                        "account_number": account.number,
                        "owner_name": account.owner_name,
                    }
                )
        houses.append({"address": house.address, "premises": premises})
    return JsonResponse(houses, safe=False)


@csrf_exempt
def api_services(request):
    if request.method != "GET" or not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    rows = [
        {"code": item.code, "name": item.name, "unit": item.unit}
        for item in Service.objects.exclude(code="keep")
    ]
    return JsonResponse(rows, safe=False)


@csrf_exempt
def api_account(request, number):
    if request.method != "GET" or not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    account = get_object_or_404(PersonalAccount.objects.select_related("premise__house"), number=number)
    return JsonResponse(account_payload(account))


@csrf_exempt
def api_balance(request, number):
    if request.method != "GET" or not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    account = get_object_or_404(PersonalAccount, number=number)
    return JsonResponse({"number": account.number, "balance": str(account.balance())})


@csrf_exempt
def api_reading(request):
    if not token_ok(request):
        return JsonResponse({"error": "Нет доступа."}, status=401)
    if request.method != "POST":
        return JsonResponse({"error": "Нужен метод POST."}, status=405)
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
        value = Decimal(str(body.get("value", "")).replace(",", "."))
    except (json.JSONDecodeError, InvalidOperation):
        return JsonResponse({"error": "Объём указан неверно."}, status=400)
    account = PersonalAccount.objects.filter(number=str(body.get("account_number", "")).strip()).first()
    service = Service.objects.filter(code=str(body.get("service_code", "water")).strip()).exclude(code="keep").first()
    if account is None or service is None:
        return JsonResponse({"error": "Счёт или услуга не найдены."}, status=404)
    source = body.get("source") or Reading.Source.CABINET
    if source not in Reading.Source.values:
        source = Reading.Source.CABINET
    reading, _created = Reading.objects.update_or_create(
        account=account,
        service=service,
        period=current_period(),
        defaults={"value": value, "source": source},
    )
    return JsonResponse(
        {
            "id": reading.id,
            "account_number": account.number,
            "service_code": service.code,
            "period": reading.period.isoformat(),
            "value": str(reading.value),
            "source": reading.source,
        }
    )
