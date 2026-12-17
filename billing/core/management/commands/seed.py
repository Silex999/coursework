from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Charge, House, PersonalAccount, Premise, Profile, Role, Service
from core.services import current_period


USERS = [
    ("office", Role.OFFICE, "Специалист абонентского отдела"),
    ("calculator", Role.CALCULATOR, "Расчётчик"),
    ("lawyer", Role.LAWYER, "Юрист"),
    ("director", Role.DIRECTOR, "Руководитель"),
]


class Command(BaseCommand):
    help = "Учебные пользователи расчёта, два дома и стартовый долг"

    def handle(self, *args, **options):
        if User.objects.filter(username="director").exists():
            self.stdout.write("Данные уже есть. Повторно не заполняю.")
            return
        for username, role, full_name in USERS:
            user = User.objects.create_user(username=username, password="demo1234")
            Profile.objects.create(user=user, role=role, full_name=full_name)

        water = Service.objects.create(
            code="water", name="Холодная вода", unit="м3", tariff=Decimal("45.00"), norm=Decimal("5.00")
        )
        Service.objects.create(
            code="keep", name="Содержание жилья", unit="м2", tariff=Decimal("25.00"), norm=Decimal("1.00")
        )

        house_a = House.objects.create(address="ул. Примерная, 1")
        house_b = House.objects.create(address="ул. Примерная, 3")
        premise_a = Premise.objects.create(house=house_a, number="12", area=Decimal("54.20"))
        premise_b = Premise.objects.create(house=house_a, number="15", area=Decimal("41.00"))
        premise_c = Premise.objects.create(house=house_b, number="4", area=Decimal("62.30"))

        PersonalAccount.objects.create(number="1001", premise=premise_a, owner_name="Иван Петров")
        account_b = PersonalAccount.objects.create(number="1002", premise=premise_b, owner_name="Мария Соколова")
        PersonalAccount.objects.create(number="1003", premise=premise_c, owner_name="Олег Никитин")

        period = current_period()
        previous = date(period.year - 1, 12, 1) if period.month == 1 else date(period.year, period.month - 1, 1)
        Charge.objects.create(
            account=account_b,
            service=water,
            period=previous,
            volume=Decimal("6.00"),
            basis=Charge.Basis.METER,
            amount=Decimal("270.00"),
        )
        self.stdout.write("Готово. Пароль: demo1234. Логины: office, calculator, lawyer, director.")
