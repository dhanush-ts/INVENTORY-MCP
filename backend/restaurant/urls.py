from django.urls import path
from .views import *

urlpatterns = [
    path('branch/', BranchAPIView.as_view()),

    path('shift/', ShiftAPIView.as_view()),
    path('shift/<int:id>/', ShiftAPIView.as_view()),

    path('emp-requirement/<int:id>/', EmployeeRequirementAPIView.as_view()),

    path('emp-pay/', EmployeePayAPIView.as_view()),
    path('emp-pay/<int:id>/', EmployeePayAPIView.as_view()),

    path('machine/', MachineAPIView.as_view()),
    path('machine/<int:id>/', MachineAPIView.as_view()),

    path('machine-condition/<str:action>/<str:id>/', MachineConditionRecordAPIView.as_view()),
    path('machine-condition/<int:id>/', MachineConditionRecordAPIView.as_view()),

    path('chat/', ChatBotAPIView.as_view()),

]