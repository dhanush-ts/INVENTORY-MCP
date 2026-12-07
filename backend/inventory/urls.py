from django.urls import path
from .views import *

urlpatterns = [
    path('qrcode/<str:id>/', QRCodeAPIView.as_view()),
    path('raw-material/', RawMaterialAPIView.as_view()),
    path('raw-material/<int:id>/', RawMaterialAPIView.as_view()),
    path('add-info/', AdditionalAPIView.as_view()),
    path('stock-list/', StockListAPIView.as_view()),
    path('stock-stats/', StockStatsAPIView.as_view()),
]