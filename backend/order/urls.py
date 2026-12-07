from django.urls import path
from .views import *

urlpatterns = [
    path("menu-item/", MenuItemAPIView.as_view()),
    path("menu-item/<int:id>/", MenuItemAPIView.as_view()),
    path("customer-order/", CustomerOrderAPIView.as_view()),
    path("prediction/<str:action>/", PredictionAPIView.as_view()),
    path("history/<str:date>/", OrderHistory.as_view()),
    path("menu-item-excel/", MenuItemExcelAPIView.as_view())
]