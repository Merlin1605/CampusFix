from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from tickets import views

urlpatterns = [
    path("", views.ticket_list, name="ticket_list"),
    path("sesizari/noua/", views.ticket_create, name="ticket_create"),
    path("sesizari/<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("sesizari/<int:pk>/status/", views.ticket_status, name="ticket_status"),
    path("sesizari/<int:pk>/poza/<str:kind>/", views.ticket_photo, name="ticket_photo"),
    path("cont/nou/", views.register, name="register"),
    path("cont/login/", auth_views.LoginView.as_view(), name="login"),
    path("cont/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("diagnostic/eroare/", views.fault, name="fault"),
    path("admin/", admin.site.urls),
]
