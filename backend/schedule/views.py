import logging
from collections import defaultdict
from datetime import date, datetime, timedelta

from django.db import transaction
from django.db.models import Count, DurationField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils.timezone import now
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from authentication.custom_auth import *
from restaurant.serializers import ShiftSerializer
from user_manager.serializers import EmployeeProfileSerializer
from utils.helper import Helper
from utils.tenancy import allowed_branch_ids, get_scoped, scope

from restaurant.models import EmployeePay, EmployeeRequirement, Shift
from user_manager.models import Employee, EmployeeAvailability

from .models import *
from .serializers import *

log = logging.getLogger(__name__)

WEEKLY_OVERTIME_THRESHOLD_HOURS = 40
MAX_CONSECUTIVE_DAYS = 3


def _parse_date(value):
    try:
        return datetime.strptime(value, '%Y-%m-%d')
    except (TypeError, ValueError):
        raise exceptions.ValidationError('date must be YYYY-MM-DD')


def _shift_hours(day, shift):
    start = datetime.combine(day, shift.start_time)
    end = datetime.combine(day, shift.end_time)
    if end <= start:  # overnight shift
        end += timedelta(days=1)
    return (end - start).total_seconds() / 3600


def _estimated_pay(pay, shift_hours, hours_this_week):
    """Base pay for the shift, plus the overtime premium once the week passes 40 h."""
    total = pay.pay_per_hour * shift_hours
    if hours_this_week > WEEKLY_OVERTIME_THRESHOLD_HOURS:
        overtime_hours = hours_this_week - WEEKLY_OVERTIME_THRESHOLD_HOURS
        total += overtime_hours * (pay.overtime_extra_pay_percent / 100) * pay.pay_per_hour
    return total


_SHIFT_DURATION = ExpressionWrapper(F('schedule__shift__end_time') - F('schedule__shift__start_time'),
                                    output_field=DurationField())


class BranchScheduleAPIView(APIView):
    """GET    /branch-schedule/<date>/  the day's roster with coverage and labour cost
    POST   /branch-schedule/<date>/  AUTO-GENERATE the roster for that day
    DELETE /branch-schedule/<date>/  clear it"""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.BRANCH_SCHEDULE

    def get(self, request, *args, **kwargs):
        date_obj = _parse_date(self.kwargs.get('date'))
        branch_id = Helper.get_branch_id(request)
        schedules = Schedule.objects.filter(
            assigned_on=date_obj, shift__branch=branch_id, is_cancelled=False
        ).select_related('employee__role', 'shift').order_by('shift__start_time')
        if not schedules.exists():
            return Response([], status=status.HTTP_200_OK)

        grouped_schedules = defaultdict(list)
        for shift in Shift.objects.filter(branch=branch_id, day=date_obj.isoweekday()).order_by('start_time'):
            for schedule in schedules.filter(shift=shift):
                grouped_schedules[shift].append(schedule)

        schedule_summary = []
        current_week_start = now().date() - timedelta(days=now().weekday())
        for shift, shift_schedules in grouped_schedules.items():
            shift_data = {"shift": ShiftSerializer(shift).data, "summary": [],
                          "scheduled_employees": defaultdict(list)}
            employee_summary = defaultdict(lambda: {"required": 0, "assigned": 0})
            total_pay = 0
            shift_hours = _shift_hours(date_obj, shift)
            for schedule in shift_schedules:
                employee = schedule.employee
                employee_type = employee.role.employee_type
                worked = Schedule.objects.filter(
                    employee=employee, assigned_on__gte=current_week_start, is_cancelled=False
                ).aggregate(total=Sum(ExpressionWrapper(F('shift__end_time') - F('shift__start_time'),
                                                        output_field=DurationField())))["total"] or timedelta(0)
                hours_this_week = worked.total_seconds() / 3600
                pay_instance = EmployeePay.objects.get(branch=shift.branch, employee_type=employee_type)
                pay = _estimated_pay(pay_instance, shift_hours, hours_this_week)
                total_pay += pay

                data = EmployeeProfileSerializer(employee, context={'request': self.request}).data
                data["schedule_id"] = schedule.id
                data["this_week_working_hours"] = hours_this_week + shift_hours
                data["pay"] = pay
                shift_data["scheduled_employees"][Helper.get_employee_type_verbose(employee_type)].append(data)
                employee_summary[employee_type]["assigned"] += 1

            for requirement in EmployeeRequirement.objects.filter(shift=shift):
                employee_summary[requirement.employee_type]["required"] = requirement.count
            for employee_type, counts in employee_summary.items():
                shift_data["summary"].append({
                    "employee_type": Helper.get_employee_type_verbose(employee_type),
                    "required": counts["required"], "assigned": counts["assigned"],
                })
            shift_data['shift']['estimated_pay'] = total_pay
            schedule_summary.append(shift_data)
        return Response(schedule_summary, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        """The automatic scheduler.

        For every shift of that weekday and every role it needs (EmployeeRequirement),
        pick employees of THIS branch who
          * declared availability covering the whole shift (EmployeeAvailability),
          * aren't already on that shift,
          * haven't worked the previous 3 days in a row (fatigue rule),
        ordered by fewest hours worked in the last two weeks (fair distribution).
        Each pick also gets an estimated cost including weekly overtime.
        The whole roster is created in one transaction: all or nothing.
        """
        date = _parse_date(self.kwargs.get('date'))
        branch = Helper.get_branch_id(request)
        if Schedule.objects.filter(assigned_on=date, shift__branch=branch).exists():
            return Response({'detail': 'Schedule already exists for this date'}, status=status.HTTP_400_BAD_REQUEST)
        day = date.isoweekday()
        two_weeks_ago = (now() - timedelta(weeks=2)).date()
        current_week_start = now().date() - timedelta(days=now().weekday())
        previous_days = [date.date() - timedelta(days=n) for n in range(MAX_CONSECUTIVE_DAYS, 0, -1)]

        schedule_summary = []
        with transaction.atomic():
            for shift in Shift.objects.filter(branch=branch, day=day).order_by('start_time'):
                shift_data = {"shift": ShiftSerializer(shift).data, "summary": [], "scheduled_employees": {}}
                total_pay = 0
                shift_hours = _shift_hours(date, shift)
                taken = set()  # one person, one role per shift

                for requirement in EmployeeRequirement.objects.filter(shift=shift):
                    required_count = requirement.count
                    employee_type = requirement.employee_type

                    # Availability is resolved in a subquery: joining it directly would
                    # duplicate employees with several matching slots and multiply the
                    # hour sums below.
                    available = EmployeeAvailability.objects.filter(
                        day=day, start_time__lte=shift.start_time, end_time__gte=shift.end_time,
                    ).values('employee')
                    worked_consecutive = Schedule.objects.filter(
                        assigned_on__in=previous_days, is_cancelled=False
                    ).values('employee').annotate(n=Count('assigned_on', distinct=True)).filter(
                        n=len(previous_days)).values('employee')
                    already_on_shift = Schedule.objects.filter(
                        shift=shift, assigned_on=date, is_cancelled=False).values('employee')

                    candidates = (
                        Employee.objects.filter(branch_id=branch, role__employee_type=employee_type,
                                                id__in=available)
                        .exclude(id__in=already_on_shift)
                        .exclude(id__in=worked_consecutive)
                        .exclude(id__in=taken)
                        .annotate(
                            hours_two_weeks=Coalesce(
                                Sum(_SHIFT_DURATION, filter=Q(schedule__assigned_on__gte=two_weeks_ago,
                                                              schedule__is_cancelled=False)),
                                Value(timedelta(0)), output_field=DurationField()),
                            hours_this_week=Coalesce(
                                Sum(_SHIFT_DURATION, filter=Q(schedule__assigned_on__gte=current_week_start,
                                                              schedule__is_cancelled=False)),
                                Value(timedelta(0)), output_field=DurationField()),
                        )
                        .order_by('hours_two_weeks', 'id')
                    )

                    scheduled_employees = []
                    pay_instance = EmployeePay.objects.get(branch_id=branch, employee_type=employee_type)
                    for employee in candidates[:required_count]:
                        schedule = Schedule.objects.create(shift=shift, employee=employee, assigned_on=date)
                        taken.add(employee.id)
                        hours_this_week = employee.hours_this_week.total_seconds() / 3600
                        pay = _estimated_pay(pay_instance, shift_hours, hours_this_week)
                        total_pay += pay
                        data = EmployeeProfileSerializer(employee, context={'request': self.request}).data
                        data["this_week_working_hours"] = hours_this_week + shift_hours
                        data["pay"] = pay
                        data["schedule_id"] = schedule.id
                        scheduled_employees.append(data)

                    shift_data["scheduled_employees"][Helper.get_employee_type_verbose(employee_type)] = scheduled_employees
                    shift_data["summary"].append({
                        "employee_type": Helper.get_employee_type_verbose(employee_type),
                        "required": required_count,
                        "assigned": len(scheduled_employees),
                    })
                shift_data['shift']['estimated_pay'] = total_pay
                schedule_summary.append(shift_data)
        return Response(schedule_summary, status=status.HTTP_201_CREATED)

    def delete(self, request, *args, **kwargs):
        date_obj = _parse_date(self.kwargs.get('date'))
        schedules = Schedule.objects.filter(assigned_on=date_obj, shift__branch=Helper.get_branch_id(request))
        with transaction.atomic():
            ScheduleRequest.objects.filter(
                shift__in=schedules.values('shift'), date=date_obj
            ).delete()
            schedules.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)  # a 204 must have no body (RFC 9110)


class EmployeeScheduleAPIView(generics.ListCreateAPIView, generics.DestroyAPIView):
    """GET    /employee-schedule/<date>/         my shifts that day (employees)
    POST   /employee-schedule/<date>/         manually assign {shift, employee}
    DELETE /employee-schedule/<schedule id>/  remove one assignment"""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.EMPLOYEE_SCHEDULE
    serializer_class = ScheduleSerializer

    def destroy(self, request, *args, **kwargs):
        instance = get_scoped(Schedule.objects.all(), request, 'shift__branch', id=self.kwargs.get('id'))
        shift, assigned_on, employee = instance.shift, instance.assigned_on, instance.employee
        self.perform_destroy(instance)
        ScheduleRequest.objects.filter(shift=shift, date=assigned_on, assigned_employee=employee) \
            .update(assigned_employee=None)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get_queryset(self):
        if self.request.user.is_owner:
            return Schedule.objects.none()
        return Schedule.objects.filter(assigned_on=self.kwargs.get('id'), employee=self.request.user,
                                       is_cancelled=False).order_by('shift__start_time')

    def create(self, request, *args, **kwargs):
        assigned_on = _parse_date(self.kwargs.get('id')).date()
        shift = get_scoped(Shift.objects.all(), request, id=request.data.get('shift'))
        # the employee must work at the shift's branch
        employee = Employee.objects.filter(id=request.data.get('employee'), branch=shift.branch).first()
        if employee is None:
            raise exceptions.NotFound('Employee not found')
        if assigned_on.isoweekday() != shift.day:
            return Response({'detail': f'This shift runs on {shift.get_day_display()}s'},
                            status=status.HTTP_400_BAD_REQUEST)
        _, created = Schedule.objects.get_or_create(shift=shift, employee=employee, assigned_on=assigned_on,
                                                    is_cancelled=False)
        if not created:
            return Response({'detail': 'Already scheduled'}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': 'Success'}, status=status.HTTP_201_CREATED)


class EmployeeEarningAPIView(APIView):
    """This week's punched hours and pay (with overtime) for the signed-in employee."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission, IsEmployee]
    functionality_type = FunctionalityType.EMPLOYEE_EARNING

    def get(self, request, *args, **kwargs):
        current_week_start = now().date() - timedelta(days=now().weekday())
        employee = request.user
        employee_pay = EmployeePay.objects.get(branch=employee.branch, employee_type=employee.role.employee_type)
        hourly_rate = employee_pay.pay_per_hour

        schedules = Schedule.objects.filter(
            employee=employee,
            punch_in__isnull=False,
            punch_out__isnull=False,
            is_cancelled=False,
            assigned_on__gte=current_week_start,   # was annotate(filter=...), which filtered nothing
        ).annotate(
            working_hours=ExpressionWrapper(F('punch_out') - F('punch_in'), output_field=DurationField()),
        ).values('assigned_on', 'working_hours').order_by('assigned_on')

        result = []
        total_hours = 0
        for entry in schedules:
            hours = entry['working_hours'].total_seconds() / 3600
            total_hours += hours
            result.append({'date': entry['assigned_on'], 'hours': round(hours, 2),
                           'pay': round(hours * hourly_rate, 2)})

        overtime_hours = max(0, total_hours - WEEKLY_OVERTIME_THRESHOLD_HOURS)
        overtime_pay = overtime_hours * (employee_pay.overtime_extra_pay_percent * hourly_rate) / 100
        return Response({
            'daily_details': result,
            'total_hours': round(total_hours, 2),
            'overtime_hours': round(overtime_hours, 2),
            'total_pay': round(total_hours * hourly_rate, 2),
            'overtime_pay': round(overtime_pay, 2),
            'grand_total_pay': round((total_hours * hourly_rate) + overtime_pay, 2)
        }, status=status.HTTP_200_OK)


class PunchInOutAPIView(APIView):
    """GET: shifts with a missed punch (15 min grace). PATCH: record a punch in/out."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.PUNCH_IN_OUT

    def get(self, request, *args, **kwargs):
        day = _parse_date(self.kwargs.get('date')).date()
        today = datetime.now().date()
        if day > today:
            return Response({'detail': 'Future dates are not allowed'}, status=status.HTTP_400_BAD_REQUEST)
        # for today only shifts that started/ended 15+ minutes ago count as "missed"
        cutoff = (datetime.now() - timedelta(minutes=15)).time() if day == today else datetime.max.time()
        schedules = Schedule.objects.filter(
            Q(punch_in__isnull=True, shift__start_time__lte=cutoff) |
            Q(punch_out__isnull=True, shift__end_time__lte=cutoff),
            assigned_on=day, is_cancelled=False, shift__branch__id=Helper.get_branch_id(self.request),
        ).select_related('shift', 'employee')
        grouped = defaultdict(list)
        for schedule in schedules:
            grouped[schedule.shift].append({
                "employee": EmployeeProfileSerializer(schedule.employee, context={'request': self.request}).data,
                "punch_in": schedule.punch_in,
                "punch_out": schedule.punch_out,
            })
        return Response([{"shift": ShiftSerializer(shift).data, "employees": employees}
                         for shift, employees in grouped.items()], status=status.HTTP_200_OK)

    def patch(self, request, *args, **kwargs):
        branches = allowed_branch_ids(request.user)
        employee = Employee.objects.filter(mobile_number=request.data.get('mobile_number'),
                                           branch_id__in=branches).first()
        if employee is None:
            return Response({'detail': 'Employee does not exist'}, status=status.HTTP_404_NOT_FOUND)
        shift = get_scoped(Shift.objects.all(), request, id=request.data.get('shift'))
        schedule = Schedule.objects.filter(employee=employee, shift=shift, assigned_on=kwargs.get('date'),
                                           is_cancelled=False).first()
        if schedule is None:
            return Response({'detail': 'Schedule not found'}, status=status.HTTP_404_NOT_FOUND)
        punch_in_time = request.data.get('punch_in')
        punch_out_time = request.data.get('punch_out')
        if punch_in_time and punch_out_time:
            return Response({'detail': "Both punch in and punch out can't be given together"},
                            status=status.HTTP_400_BAD_REQUEST)
        if punch_in_time:
            if schedule.punch_in:
                return Response({'detail': 'Already punch in'}, status=status.HTTP_400_BAD_REQUEST)
            schedule.punch_in = punch_in_time
        else:
            if not schedule.punch_in:
                return Response({'detail': 'Punch In first'}, status=status.HTTP_400_BAD_REQUEST)
            if schedule.punch_out:
                return Response({'detail': 'Already punch out'}, status=status.HTTP_400_BAD_REQUEST)
            schedule.punch_out = punch_out_time
        schedule.save()
        return Response({'detail': 'Success'}, status=status.HTTP_200_OK)


class AvailableEmployeesView(APIView):
    """Who could still cover a shift on a date (for manual assignment)."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.AVAILABLE_EMPLOYEES

    def get(self, request, *args, **kwargs):
        shift = get_scoped(Shift.objects.all(), request, id=request.query_params.get('shift'))
        employee_type = Helper.get_employee_type_no(request.query_params.get('employee_type'))
        day = _parse_date(self.kwargs.get('date'))
        available = EmployeeAvailability.objects.filter(
            day=day.isoweekday(),
            start_time__lte=shift.start_time,
            end_time__gte=shift.end_time,
            employee__branch=shift.branch,              # never another branch's staff
            employee__role__employee_type=employee_type,
        ).values('employee')
        busy = Schedule.objects.filter(shift=shift, assigned_on=day, is_cancelled=False).values('employee')
        employees = Employee.objects.filter(id__in=available).exclude(id__in=busy).order_by('first_name')
        return Response(EmployeeProfileSerializer(employees, context={'request': self.request}, many=True).data,
                        status=status.HTTP_200_OK)


class ScheduleCancelRequestAPIView(generics.ListCreateAPIView, generics.UpdateAPIView):
    """Employees ask to drop a shift; a manager (or the owner, for managers) decides."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = ScheduleCancelRequestSerializer
    functionality_type = FunctionalityType.CANCEL_REQUEST
    lookup_field = 'id'

    def get_queryset(self):
        return scope(ScheduleCancelRequest.objects.all(), self.request, 'schedule__employee__branch')

    def get(self, request, *args, **kwargs):
        if request.user.is_owner:
            return Response([], status=status.HTTP_200_OK)
        queryset = ScheduleCancelRequest.objects.filter(schedule__employee=request.user).order_by('-requested_at')
        return Response(self.get_serializer(queryset, many=True).data, status=status.HTTP_200_OK)

    def create(self, request, *args, **kwargs):
        if request.user.is_owner:
            return Response({'detail': 'Only employees can request a cancellation'},
                            status=status.HTTP_403_FORBIDDEN)
        # you can only ask to cancel YOUR OWN upcoming shift
        schedule = Schedule.objects.filter(id=request.data.get('schedule'), employee=request.user,
                                           is_cancelled=False).first()
        if schedule is None:
            raise exceptions.NotFound('Schedule not found')
        if ScheduleCancelRequest.objects.filter(schedule=schedule).exists():
            return Response({'detail': 'Already requested for this schedule'}, status=status.HTTP_400_BAD_REQUEST)
        reason = (request.data.get('reason') or '').strip()
        if not reason:
            return Response({'detail': 'reason is required'}, status=status.HTTP_400_BAD_REQUEST)
        cancel_request = ScheduleCancelRequest.objects.create(schedule=schedule, reason=reason[:2000])
        return Response(self.get_serializer(cancel_request).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        cancel_request = self.get_object()
        requester = cancel_request.schedule.employee
        is_manager_request = requester.role.employee_type == EmployeeType.MANAGER
        if request.user.is_owner:
            allowed = True
        else:
            # managers decide for their staff; a manager's own request goes to the owner
            allowed = (requester.id != request.user.id) and not is_manager_request
        if not allowed:
            return Response({'detail': 'You cannot decide on this request'}, status=status.HTTP_403_FORBIDDEN)
        if cancel_request.is_approved is not None:
            return Response({'detail': 'This request was already decided'}, status=status.HTTP_400_BAD_REQUEST)
        decision = request.data.get('is_approved')
        if not isinstance(decision, bool):
            return Response({'detail': 'is_approved must be true or false'}, status=status.HTTP_400_BAD_REQUEST)
        cancel_request.is_approved = decision   # only the decision can change, not the schedule or reason
        cancel_request.save()
        return Response(self.get_serializer(cancel_request).data, status=status.HTTP_200_OK)


class ScheduleCancelRequestReceivedAPIView(generics.ListAPIView):
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    serializer_class = ScheduleCancelRequestSerializer
    functionality_type = FunctionalityType.CANCEL_REQUEST_RECEIVE

    def get_queryset(self):
        qs = ScheduleCancelRequest.objects.filter(
            schedule__employee__branch__id=Helper.get_branch_id(self.request))
        if self.request.user.is_owner:
            qs = qs.filter(schedule__employee__role__employee_type=EmployeeType.MANAGER)
        else:
            qs = qs.exclude(schedule__employee__role__employee_type=EmployeeType.MANAGER) \
                   .exclude(schedule__employee=self.request.user)
        return qs.order_by('-requested_at')


class ScheduleRequestAPIView(APIView):
    """Open shifts: a manager posts one, eligible colleagues of that role claim it."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.SCHEDULE_REQUEST

    def get(self, request, *args, **kwargs):
        if request.user.is_owner:
            queryset = scope(ScheduleRequest.objects.all(), request, 'shift__branch', current_branch=True)
        else:
            queryset = ScheduleRequest.objects.filter(shift__branch=request.user.branch,
                                                      employee_type=request.user.role.employee_type)
        queryset = queryset.filter(date__gte=date.today()).order_by('date', 'shift__start_time')
        serializer = ScheduleRequestSerializer(queryset, many=True, context={'request': self.request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        shift = get_scoped(Shift.objects.all(), request, id=request.data.get('shift'))
        when = _parse_date(request.data.get('date')).date()
        if when.isoweekday() != shift.day:
            return Response({'detail': f'This shift runs on {shift.get_day_display()}s'},
                            status=status.HTTP_400_BAD_REQUEST)
        ScheduleRequest.objects.create(
            shift=shift, date=when,
            employee_type=Helper.get_employee_type_no(request.data.get('employee_type')),
        )
        return Response({'detail': 'Requested Successfully'}, status=status.HTTP_201_CREATED)

    def patch(self, request, *args, **kwargs):
        if request.user.is_owner:
            return Response({'detail': 'Only employees can claim open shifts'}, status=status.HTTP_403_FORBIDDEN)
        schedule_request = ScheduleRequest.objects.filter(
            id=kwargs.get('id'), shift__branch=request.user.branch,
            employee_type=request.user.role.employee_type,
        ).first()
        if schedule_request is None:
            raise exceptions.NotFound('Open shift not found')
        with transaction.atomic():
            schedule_request = ScheduleRequest.objects.select_for_update().get(id=schedule_request.id)
            if schedule_request.assigned_employee:
                return Response({'detail': 'Already filled this shift'}, status=status.HTTP_400_BAD_REQUEST)
            if not schedule_request.is_eligible(self.request.user):
                return Response({'detail': 'You are not eligible for this schedule'}, status=status.HTTP_400_BAD_REQUEST)
            schedule_request.assigned_employee = request.user
            schedule_request.save()
        return Response({'detail': 'Success'}, status=status.HTTP_200_OK)


class ScheduleAddtionalInfo(APIView):
    """Dates in a month that already have a roster (for the calendar)."""
    authentication_classes = [IsAuthenticated]
    permission_classes = [GenericRoleBasedPermission]
    functionality_type = FunctionalityType.BRANCH_SCHEDULE

    def get(self, request, *args, **kwargs):
        try:
            month = int(request.query_params.get('month'))
            year = int(request.query_params.get('year'))
        except (TypeError, ValueError):
            return Response({'detail': 'month and year are required'}, status=status.HTTP_400_BAD_REQUEST)
        schedules = Schedule.objects.filter(assigned_on__year=year, assigned_on__month=month)
        if request.user.is_owner and not request.query_params.get('branch'):
            schedules = scope(schedules, request, 'shift__branch')
        else:
            schedules = scope(schedules, request, 'shift__branch', current_branch=True)
        dates = schedules.order_by('assigned_on').values_list('assigned_on', flat=True).distinct()
        return Response(list(dates), status=status.HTTP_200_OK)
