from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("tickets/", views.tickets, name="tickets"),
    path("tickets/new/", views.ticket_add, name="ticket_add"),
    path("tickets/<int:ticket_id>/", views.ticket_detail, name="ticket_detail"),
    path("api/tickets/", views.api_tickets, name="api_tickets"),
    path("api/tickets/<int:ticket_id>/", views.api_ticket, name="api_ticket"),
]
