from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum


class Role(models.TextChoices):
    OFFICE = "office", "Абонентский отдел"
    CALCULATOR = "calculator", "Расчётчик"
    LAWYER = "lawyer", "Юрист"
    DIRECTOR = "director", "Руководитель"


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices)
    full_name = models.CharField(max_length=120)

    def __str__(self):
        return self.full_name


class House(models.Model):
    address = models.CharField("Адрес", max_length=200)

    class Meta:
        ordering = ["address"]

    def __str__(self):
        return self.address


class Premise(models.Model):
    house = models.ForeignKey(House, on_delete=models.CASCADE, related_name="premises")
    number = models.CharField("Номер помещения", max_length=20)
    area = models.DecimalField("Площадь, м2", max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["house", "number"]

    def __str__(self):
        return f"{self.house.address}, пом. {self.number}"


class PersonalAccount(models.Model):
    number = models.CharField("Номер", max_length=20, unique=True)
    premise = models.ForeignKey(Premise, on_delete=models.PROTECT, related_name="accounts")
    owner_name = models.CharField("Плательщик", max_length=120)

    class Meta:
        ordering = ["number"]

    def __str__(self):
        return self.number

    def balance(self):
        charges = self.charges.aggregate(total=Sum("amount"))["total"] or Decimal("0")
        payments = self.payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")
        return charges - payments


class Service(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=80)
    unit = models.CharField(max_length=20)
    tariff = models.DecimalField(max_digits=10, decimal_places=2)
    norm = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.name


class Reading(models.Model):
    class Source(models.TextChoices):
        CABINET = "cabinet", "Личный кабинет"
        OFFICE = "office", "Офис"
        MESSAGE = "message", "Сообщение"

    account = models.ForeignKey(PersonalAccount, on_delete=models.CASCADE, related_name="readings")
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    period = models.DateField()
    value = models.DecimalField("Объём", max_digits=10, decimal_places=2)
    source = models.CharField(max_length=20, choices=Source.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("account", "service", "period")]
        ordering = ["-period", "service"]


class Charge(models.Model):
    class Basis(models.TextChoices):
        METER = "meter", "Прибор"
        AVERAGE = "average", "Среднее"
        NORM = "norm", "Норматив"

    account = models.ForeignKey(PersonalAccount, on_delete=models.CASCADE, related_name="charges")
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    period = models.DateField()
    volume = models.DecimalField(max_digits=10, decimal_places=2)
    basis = models.CharField(max_length=20, choices=Basis.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        unique_together = [("account", "service", "period")]
        ordering = ["-period", "service"]


class Payment(models.Model):
    account = models.ForeignKey(PersonalAccount, on_delete=models.CASCADE, related_name="payments")
    paid_on = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-paid_on"]


class Claim(models.Model):
    class Status(models.TextChoices):
        SENT = "sent", "Направлена жителю"
        COURT = "court", "Передана в суд"
        PAID = "paid", "Долг погашен"

    account = models.ForeignKey(PersonalAccount, on_delete=models.PROTECT, related_name="claims")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SENT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
