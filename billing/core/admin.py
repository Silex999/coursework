from django.contrib import admin

from .models import Charge, Claim, House, Payment, PersonalAccount, Premise, Profile, Reading, Service

admin.site.register(Profile)
admin.site.register(House)
admin.site.register(Premise)
admin.site.register(PersonalAccount)
admin.site.register(Service)
admin.site.register(Reading)
admin.site.register(Charge)
admin.site.register(Payment)
admin.site.register(Claim)
