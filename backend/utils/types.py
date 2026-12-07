class UserType:
    OWNER = 1
    EMPLOYEE = 2 

class EmployeeType:
    MANAGER = 1
    SUPERVISOR = 2
    COOK = 3
    CASHIER = 4

class MetricType:
    KG = 1
    GRAM = 2
    ML = 3
    PIECE = 4
    UNIT = 5
    LTR = 6

class PermissionType:
    READ = 1
    UPDATE = 2
    DELETE = 3
    CREATE = 4
    
class FunctionalityType:
    PROFILE = 1
    QRCODE = 2
    RAW_MATERIAL = 3
    BRANCH = 4
    STOCK = 5
    AVAILABILITY = 6
    SHIFT = 7
    EMP_REQUIREMENT = 8
    BRANCH_SCHEDULE = 9
    EMPLOYEE_SCHEDULE = 10
    AVAILABLE_EMPLOYEES = 11
    PUNCH_IN_OUT = 12
    EMPLOYEE = 13
    CANCEL_REQUEST = 14
    CANCEL_REQUEST_RECEIVE = 15
    SCHEDULE_REQUEST = 16
    EMPLOYEE_PAY = 17
    MACHINE = 18
    MACHINE_CONDITION = 19
    MENU_ITEM = 20
    CUSTOMER_ORDER = 21
    PREDICTION = 22
    ORDER_HISTORY = 23
    EMPLOYEE_EARNING = 24
    MENU_ITEM_EXCEL = 25

class ConditionType:
    GOOD = 1
    EXPIRED = 2