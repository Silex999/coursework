from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("houses/", views.houses, name="houses"),
    path("houses/<int:house_id>/premise/", views.premise_add, name="premise_add"),
    path("accounts/", views.accounts, name="accounts"),
    path("accounts/<int:account_id>/", views.account_detail, name="account_detail"),
    path("readings/new/", views.reading_add, name="reading_add"),
    path("billing/", views.billing, name="billing"),
    path("payments/new/", views.payment_add, name="payment_add"),
    path("claims/", views.claims, name="claims"),
    path("claims/send/<int:account_id>/", views.claim_send, name="claim_send"),
    path("claims/<int:claim_id>/court/", views.claim_court, name="claim_court"),
    path("api/houses/", views.api_houses, name="api_houses"),
    path("api/services/", views.api_services, name="api_services"),
    path("api/accounts/<str:number>/", views.api_account, name="api_account"),
    path("api/accounts/<str:number>/balance/", views.api_balance, name="api_balance"),
    path("api/readings/", views.api_reading, name="api_reading"),
]
