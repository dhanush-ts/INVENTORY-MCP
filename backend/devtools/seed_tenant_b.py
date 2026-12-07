"""Seed a second, fully synthetic tenant into the TEST database copy.

Every object type that the API exposes by id gets one record here, so the security
tests can attack each endpoint with a foreign id and expect 404. Nothing here is
real data: names and phone numbers are invented (555 numbers).
"""

from datetime import date, time, timedelta


def seed(password: str) -> dict:
    from authentication.models import Role
    from inventory.models import QRCode, RawMaterial, Stage
    from order.models import Ingredient, MenuItem
    from restaurant.models import (Branch, EmployeePay, EmployeeRequirement, Machine,
                                   MachineConditionRecord, Restaurant, Shift)
    from schedule.models import Schedule, ScheduleCancelRequest, ScheduleRequest
    from user_manager.models import Employee, EmployeeAvailability, Owner
    from utils.types import EmployeeType, MetricType

    restaurant = Restaurant.objects.create(name="Harbour Bistro")
    branch = Branch.objects.create(restaurant=restaurant, location="Harbourfront",
                                   address="1 Pier Road", contact_number="5550000000")
    owner = Owner.objects.create(first_name="Hana", last_name="Brooks", mobile_number="5550000001",
                                 password=password, restaurant=restaurant)
    roles = {r.employee_type: r for r in Role.objects.all()}
    manager = Employee.objects.create(first_name="Marco", last_name="Lee", mobile_number="5550000002",
                                      password=password, employee_id="HB-M1", role=roles[EmployeeType.MANAGER],
                                      branch=branch)
    cook = Employee.objects.create(first_name="Chen", last_name="Wu", mobile_number="5550000003",
                                   password=password, employee_id="HB-C1", role=roles[EmployeeType.COOK],
                                   branch=branch)

    stage = Stage.objects.create(stage="Kitchen", branch=branch)
    raw_material = RawMaterial.objects.create(name="Saffron", quantity=1, quantity_metric=MetricType.KG,
                                              branch=branch, usage=1, usage_metric=MetricType.GRAM)
    qr = QRCode.objects.create(id="TENANTBQR0000000000000001", image="qr_codes/b/1.png",
                               raw_material=raw_material, stage=stage, cost=900)
    ingredient = Ingredient.objects.create(raw_material=raw_material, usage=2)
    menu_item = MenuItem.objects.create(name="Saffron Risotto", price=24)
    menu_item.ingredients.set([ingredient])

    machine = Machine.objects.create(name="Walk-in freezer", branch=branch, upper_bound=-15,
                                     lower_bound=-25, normal_level=-18, metric=1)
    MachineConditionRecord.objects.create(machine=machine, recorded_on=date.today() - timedelta(days=1),
                                          morning_value=-10)  # abnormal on purpose

    today = date.today()
    shift = Shift.objects.create(name="Harbour lunch", start_time=time(10), end_time=time(18),
                                 day=today.isoweekday(), branch=branch)
    requirement = EmployeeRequirement.objects.get(shift=shift, employee_type=EmployeeType.COOK)
    pay = EmployeePay.objects.get(branch=branch, employee_type=EmployeeType.COOK)
    availability = EmployeeAvailability.objects.create(employee=cook, day=today.isoweekday(),
                                                       start_time=time(8), end_time=time(20))
    schedule = Schedule.objects.create(shift=shift, employee=cook, assigned_on=today)
    cancel_request = ScheduleCancelRequest.objects.create(schedule=schedule, reason="Doctor's appointment")
    schedule_request = ScheduleRequest.objects.create(shift=shift, employee_type=EmployeeType.COOK,
                                                      date=today + timedelta(days=7))

    return {
        "restaurant": restaurant.id, "branch": branch.id,
        "owner_mobile": owner.mobile_number, "manager_mobile": manager.mobile_number,
        "cook_mobile": cook.mobile_number, "cook_id": cook.id, "manager_id": manager.id,
        "raw_material": raw_material.id, "qr_code": qr.id, "stage": stage.id,
        "menu_item": menu_item.id, "machine": machine.id, "shift": shift.id,
        "requirement": requirement.id, "pay": pay.id, "availability": availability.id,
        "schedule": schedule.id, "cancel_request": cancel_request.id,
        "schedule_request": schedule_request.id,
    }
