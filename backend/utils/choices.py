from .types import *

class Choice:
    quantity_metric_choices = [
        (MetricType.UNIT, "Unit"),
        (MetricType.GRAM, "Gram"),
        (MetricType.KG, "Kilogram"),
        (MetricType.LTR, "Ltr"),
        (MetricType.ML, "Ml"),
    ]

    usage_metric_choices = [
        (MetricType.UNIT, "Unit"),
        (MetricType.GRAM, "Gram"),
        (MetricType.ML, "Ml"),
        (MetricType.PIECE, "Piece")
    ]

    condition_choices = [
        (ConditionType.GOOD, "Good"),
        (ConditionType.EXPIRED, "Expired"),
    ]

    permission_choices = [
        (PermissionType.CREATE, 'create'),
        (PermissionType.READ, 'read'),
        (PermissionType.UPDATE, 'update'),
        (PermissionType.DELETE, 'delete')
    ]

    employee_type_choices = [
        (EmployeeType.MANAGER, 'manager'),
        (EmployeeType.SUPERVISOR, 'supervisor'),
        (EmployeeType.CASHIER, 'cashier'),
        (EmployeeType.COOK, 'cook'),
    ]

    functionality_choices = [
       (FunctionalityType.PROFILE, 'profile'),
       (FunctionalityType.QRCODE, 'qr_code'),
       (FunctionalityType.BRANCH, 'branch'),
       (FunctionalityType.RAW_MATERIAL, 'raw_material'),
       (FunctionalityType.STOCK, 'stock'),
       (FunctionalityType.AVAILABILITY, 'availability'),
       (FunctionalityType.SHIFT, 'shift'),
       (FunctionalityType.EMP_REQUIREMENT, 'emp_requirement'),
       (FunctionalityType.BRANCH_SCHEDULE, 'branch_schedule'),
       (FunctionalityType.EMPLOYEE_SCHEDULE, 'employee_schedule'),
       (FunctionalityType.AVAILABLE_EMPLOYEES, 'available_employees'),
       (FunctionalityType.PUNCH_IN_OUT, 'punch_in_out'),
       (FunctionalityType.EMPLOYEE, 'employee'),
       (FunctionalityType.CANCEL_REQUEST, 'cancel_request'),
       (FunctionalityType.CANCEL_REQUEST_RECEIVE, 'cancel_request_receive'),
       (FunctionalityType.SCHEDULE_REQUEST, 'schedule_request'),
       (FunctionalityType.EMPLOYEE_PAY, 'employee_pay'),
       (FunctionalityType.MACHINE, 'machine'),
       (FunctionalityType.MACHINE_CONDITION, 'machine_condition'),
       (FunctionalityType.MENU_ITEM, 'menu_item'),
       (FunctionalityType.CUSTOMER_ORDER, 'customer_order'),
       (FunctionalityType.PREDICTION, 'prediction'),
       (FunctionalityType.ORDER_HISTORY, 'order_history'),
       (FunctionalityType.EMPLOYEE_EARNING, 'employee_earning'),
       (FunctionalityType.MENU_ITEM_EXCEL, 'menu_item_excel'),
    ]

    day_choices = [
        (1, 'Monday'),
        (2, 'Tuesday'),
        (3, 'Wednesday'),
        (4, 'Thursday'),
        (5, 'Friday'),
        (6, 'Saturday'),
        (7, 'Sunday'),
    ]
    
    machine_condition_measuring_metric_choices = [
        (1, 'Celsius')
    ]