from django.utils import timezone
from datetime import datetime
import jwt
from django.conf import settings
from user_manager.models import *
from utils.types import *

class UserHelper:
    
    @staticmethod
    def get_owner_permissions():
        included_permissions = {

            #  INVENTORY

            FunctionalityType.QRCODE : [
                    PermissionType.READ,
                    PermissionType.UPDATE,
                    PermissionType.DELETE,
                ],
            FunctionalityType.RAW_MATERIAL : [
                    PermissionType.READ,
                    PermissionType.CREATE,
                    PermissionType.DELETE,
                ],
            FunctionalityType.STOCK : [
                    PermissionType.READ
                ],

            # RESTAURANT

            FunctionalityType.BRANCH : [
                    PermissionType.READ,
                    PermissionType.CREATE,
                ],
            FunctionalityType.SHIFT : [
                    PermissionType.READ,
                    PermissionType.CREATE,
                    PermissionType.UPDATE,
                ],
            FunctionalityType.EMP_REQUIREMENT: [
                    PermissionType.READ,
                    PermissionType.UPDATE,
                ],
            FunctionalityType.EMPLOYEE_PAY: [
                    PermissionType.READ,
                    PermissionType.UPDATE
                ],
            FunctionalityType.MACHINE: [
                    PermissionType.READ,
                    PermissionType.CREATE,
                    PermissionType.DELETE
                ],
            FunctionalityType.MACHINE_CONDITION: [
                    PermissionType.READ,
                    PermissionType.UPDATE
                ],

            # SCHEDULE

            FunctionalityType.BRANCH_SCHEDULE: [
                    PermissionType.READ, 
                    PermissionType.CREATE, 
                    PermissionType.DELETE
                ],
            FunctionalityType.EMPLOYEE_SCHEDULE: [
                    PermissionType.CREATE,
                    PermissionType.DELETE
                ],
            FunctionalityType.PUNCH_IN_OUT: [
                    PermissionType.UPDATE,
                    PermissionType.READ
                ],
            FunctionalityType.AVAILABLE_EMPLOYEES: [
                    PermissionType.READ
                ],
            FunctionalityType.CANCEL_REQUEST: [
                    PermissionType.UPDATE
                ],
            FunctionalityType.CANCEL_REQUEST_RECEIVE: [
                    PermissionType.READ
                ],
            FunctionalityType.SCHEDULE_REQUEST: [
                    PermissionType.CREATE
                ],
            FunctionalityType.EMPLOYEE_EARNING: [
                    PermissionType.READ
                ],

            # USER MANAGER

            FunctionalityType.PROFILE: [
                    PermissionType.READ,
                    PermissionType.UPDATE
                ],
            FunctionalityType.AVAILABILITY: [
                    PermissionType.READ
                ],
            FunctionalityType.EMPLOYEE: [
                    PermissionType.CREATE,
                    PermissionType.READ
                ],

            # ORDER

            FunctionalityType.PREDICTION: [
                    PermissionType.READ
                ],
            FunctionalityType.MENU_ITEM: [
                    PermissionType.CREATE,
                    PermissionType.READ,
                    PermissionType.DELETE
                ],
            FunctionalityType.ORDER_HISTORY: [
                    PermissionType.READ,
                ],
            FunctionalityType.MENU_ITEM_EXCEL: [
                    PermissionType.CREATE
                ]
        }
        return included_permissions