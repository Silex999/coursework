from django.conf import settings
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=120)
    account_number = models.CharField("Лицевой счёт", max_length=20)

    def __str__(self):
        return self.full_name

    def get_role_display(self):
        return "Житель"
