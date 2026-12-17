from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Profile, Role, Ticket


USERS = [
    ("dispatcher", Role.DISPATCHER, "Диспетчер АДС"),
    ("master", Role.MASTER, "Мастер"),
    ("director", Role.DIRECTOR, "Руководитель"),
]


class Command(BaseCommand):
    help = "Учебные пользователи журнала и одна открытая авария"

    def handle(self, *args, **options):
        if User.objects.filter(username="dispatcher").exists():
            self.stdout.write("Данные уже есть. Повторно не заполняю.")
            return
        users = {}
        for username, role, full_name in USERS:
            user = User.objects.create_user(username=username, password="demo1234")
            Profile.objects.create(user=user, role=role, full_name=full_name)
            users[username] = user
        Ticket.objects.create(
            account_number="1001",
            address="ул. Примерная, 1, пом. 12",
            author_name="Иван Петров",
            text="Течь стояка холодной воды на кухне.",
            priority=Ticket.Priority.ACCIDENT,
            status=Ticket.Status.PROGRESS,
            assignee=users["master"],
        )
        self.stdout.write("Готово. Пароль: demo1234. Логины: dispatcher, master, director.")
