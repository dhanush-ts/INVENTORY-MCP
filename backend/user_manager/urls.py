from django.urls import path
from .views import *

urlpatterns = [
    path('profile/', ProfileAPIView.as_view()),
    path('availability/', AvailabilityAPIView.as_view()),
    path('availability/<int:id>/', AvailabilityAPIView.as_view()),
    path('employee/', EmployeeAPIView.as_view()),
]