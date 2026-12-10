from django.urls import path

from . import views

urlpatterns = [
    path("", views.overview, name="dashboard"),
    path("orders/", views.orders, name="dashboard_orders"),
    path("orders/<uuid:order_id>/", views.order_detail, name="dashboard_order"),
]
