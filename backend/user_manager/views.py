from rest_framework.response import Response
from rest_framework import generics, permissions, status
from authentication.custom_auth import *
from .serializers import *
from .models import *
from utils.helper import Helper

class ProfileAPIView(generics.RetrieveUpdateAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.PROFILE

    def get_serializer_class(self):
        return OwnerProfileSerializer if self.request.user.is_owner else EmployeeProfileSerializer

    def get_object(self):
        return self.request.user


class AvailabilityAPIView(generics.ListCreateAPIView, generics.DestroyAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.AVAILABILITY
    serializer_class = EmployeeAvailabilitySerializer
    lookup_field = 'id'

    def get_queryset(self):
        if not self.request.user.is_owner:
            return EmployeeAvailability.objects.filter(employee=self.request.user).order_by('day', 'start_time')
        else:
            return EmployeeAvailability.objects.filter(
                    employee__branch__id=Helper.get_branch_id(self.request)   # validated against the tenant
                ).order_by('day', 'start_time')

    def post(self, request, *args, **kwargs):
        if request.user.is_owner:
            return Response({'detail': 'Only employees declare availability'}, status=status.HTTP_403_FORBIDDEN)
        try:
            data = self.request.data
            availability = EmployeeAvailability.objects.create(
                employee = self.request.user,
                day = Helper.get_day_no(data.get('day')),
                start_time = data.get('start_time'),
                end_time = data.get('end_time')
            )
            serializer = self.serializer_class(availability, context={'request': self.request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            print(e)
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        

class EmployeeAPIView(generics.ListCreateAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.EMPLOYEE
    serializer_class = EmployeeProfileSerializer

    def get_queryset(self):
        return Employee.objects.filter(branch=Helper.get_branch_id(self.request))

    def create(self, request, *args, **kwargs):
        try:
            employee_type = Helper.get_employee_type_no(request.data.get('employee_type'))
        except KeyError:
            return Response({'detail': 'Unknown employee_type'}, status=status.HTTP_400_BAD_REQUEST)
        # Managers may hire staff but not other managers; only the owner can.
        if not request.user.is_owner and employee_type == EmployeeType.MANAGER:
            return Response({'detail': 'Only the owner can add managers'}, status=status.HTTP_403_FORBIDDEN)
        data = {k: request.data.get(k) for k in ('first_name', 'last_name', 'email', 'mobile_number',
                                                  'employee_id', 'salary') if request.data.get(k) is not None}
        data['role'] = Role.objects.get(employee_type=employee_type).id
        data['branch'] = Helper.get_branch_id(request)
        serializer = EmployeeCreateSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        employee = serializer.save()
        return Response(EmployeeProfileSerializer(employee).data, status=status.HTTP_201_CREATED)
