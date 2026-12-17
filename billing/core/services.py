from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import Charge, PersonalAccount, Reading, Service


def current_period():
    today = timezone.localdate()
    return date(today.year, today.month, 1)


def run_billing(period):
    """Считает начисления за период. Основание сохраняется: прибор, среднее или норматив."""
    created = 0
    services = list(Service.objects.all())
    accounts = list(PersonalAccount.objects.select_related("premise"))
    with transaction.atomic():
        for account in accounts:
            for service in services:
                if Charge.objects.filter(account=account, service=service, period=period).exists():
                    continue
                reading = Reading.objects.filter(account=account, service=service, period=period).first()
                if service.code == "keep":
                    basis = Charge.Basis.NORM
                    volume = account.premise.area
                elif reading:
                    basis = Charge.Basis.METER
                    volume = reading.value
                else:
                    previous = (
                        Charge.objects.filter(account=account, service=service, period__lt=period)
                        .order_by("-period")
                        .first()
                    )
                    if previous:
                        basis = Charge.Basis.AVERAGE
                        volume = previous.volume
                    else:
                        basis = Charge.Basis.NORM
                        volume = service.norm
                amount = (volume * service.tariff).quantize(Decimal("0.01"))
                Charge.objects.create(
                    account=account,
                    service=service,
                    period=period,
                    volume=volume,
                    basis=basis,
                    amount=amount,
                )
                created += 1
    return created
