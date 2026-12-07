from django.urls import path
from .views import *

urlpatterns = [

    path('branch-schedule/<str:date>/', BranchScheduleAPIView.as_view()),

    path('employee-schedule/<str:id>/', EmployeeScheduleAPIView.as_view()),
    path('punch-in-out/<str:date>/', PunchInOutAPIView.as_view()),

    path('employee-earning/', EmployeeEarningAPIView.as_view()),

    path('available-employees/<str:date>/', AvailableEmployeesView.as_view()),

    path('cancel-request/', ScheduleCancelRequestAPIView.as_view()),
    path('cancel-request/<int:id>/', ScheduleCancelRequestAPIView.as_view()),
    path('cancel-request/received/', ScheduleCancelRequestReceivedAPIView.as_view()),

    path('schedule-request/', ScheduleRequestAPIView.as_view()),
    path('schedule-request/<int:id>/', ScheduleRequestAPIView.as_view()),
    
    path('schedule-created/', ScheduleAddtionalInfo.as_view()),
]