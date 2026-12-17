from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Profile


class Command(BaseCommand):
    help = "Учебный житель кабинета, привязанный к счёту 1001"

    def handle(self, *args, **options):
        if User.objects.filter(username="resident").exists():
            self.stdout.write("Данные уже есть. Повторно не заполняю.")
            return
        user = User.objects.create_user(username="resident", password="demo1234")
        Profile.objects.create(user=user, full_name="Иван Петров", account_number="1001")
        self.stdout.write("Готово. Логин resident, пароль demo1234, счёт 1001.")
