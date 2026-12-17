from django.conf import settings
from django.db import models


class Role(models.TextChoices):
    DISPATCHER = "dispatcher", "Диспетчер"
    MASTER = "master", "Мастер"
    DIRECTOR = "director", "Руководитель"


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices)
    full_name = models.CharField(max_length=120)

    def __str__(self):
        return self.full_name


class Ticket(models.Model):
    class Priority(models.TextChoices):
        ACCIDENT = "accident", "Авария"
        NORMAL = "normal", "Текущая"

    class Status(models.TextChoices):
        NEW = "new", "Новая"
        PLANNED = "planned", "В плане"
        PROGRESS = "progress", "В работе"
        DONE = "done", "Закрыта"

    account_number = models.CharField("Лицевой счёт", max_length=20, blank=True)
    address = models.CharField("Адрес", max_length=200)
    author_name = models.CharField("Кто сообщил", max_length=120, blank=True)
    text = models.TextField("Текст")
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="tickets_assigned",
    )
    result = models.TextField("Результат", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def as_dict(self):
        return {
            "id": self.id,
            "account_number": self.account_number,
            "address": self.address,
            "author_name": self.author_name,
            "text": self.text,
            "priority": self.priority,
            "priority_label": self.get_priority_display(),
            "status": self.status,
            "status_label": self.get_status_display(),
            "result": self.result,
            "created_at": self.created_at.isoformat(),
        }
