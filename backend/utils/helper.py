import random
import string
import os
import qrcode
from inventory.models import QRCode
from rest_framework import exceptions
from restaurant.models import Branch
from .choices import Choice

class Helper:
    @staticmethod
    def generate_random_string():
        characters = string.ascii_letters + string.digits
        random_string = ''.join(random.choice(characters) for _ in range(25))
        return random_string

    @staticmethod
    def generate_qrcode(request_id, count=10):
        i=1
        directory = os.path.join('media', 'qr_codes', str(request_id))
        os.makedirs(directory, exist_ok=True)
        while(i<=count):
            try:
                random_string = Helper.generate_random_string()
                img = qrcode.make(random_string, border=2)
                img_filename = f'{i}_{random_string}.png'
                img_path = os.path.join(directory, img_filename)
                img.save(img_path)
                QRCode.objects.create(id=random_string, image=f"qr_codes/{request_id}/{img_filename}")
                i+=1
            except Exception as e:
                print(e)
    
    @staticmethod
    def get_branch_id(request):
        """Branch this request operates on, validated against the caller's tenant
        (see utils/tenancy.py). Owners pass ?branch=<id>; employees are pinned."""
        from .tenancy import resolve_branch_id
        return resolve_branch_id(request)

    @staticmethod
    def get_branch(request):
        id = Helper.get_branch_id(request)
        return Branch.objects.get(id=id)
        
    @staticmethod
    def get_restaurant_id(request):
        if request.user.is_owner:
            return request.user.restaurant
        else:
            return request.user.branch.restaurant
        
    @staticmethod
    def get_day_no(day):
        day_mapping = {v: k for k, v in Choice.day_choices}
        return day_mapping[day]

    @staticmethod
    def get_quantity_metric_no(metric):
        metric_mapping = {v: k for k, v in Choice.quantity_metric_choices}
        return metric_mapping[metric]
    
    @staticmethod
    def get_usage_metric_no(metric):
        metric_mapping = {v: k for k, v in Choice.usage_metric_choices}
        return metric_mapping[metric]
    
    @staticmethod
    def get_condition_no(condition):
        condition_mapping = {v: k for k, v in Choice.condition_choices}
        return condition_mapping[condition]
    
    @staticmethod
    def get_employee_type_no(employee):
        employee_type_mapping = {v: k for k, v in Choice.employee_type_choices}
        return employee_type_mapping[employee]
    
    @staticmethod
    def get_machine_metric_no(metric):
        machine_metric_mapping = {v: k for k, v in Choice.machine_condition_measuring_metric_choices}
        return machine_metric_mapping[metric]
    
    @staticmethod
    def get_employee_type_verbose(type):
        mapping = {k: v for k, v in Choice.employee_type_choices}
        return mapping[type]
    
    @staticmethod
    def get_functionality_type_verbose(type):
        mapping = {k: v for k, v in Choice.functionality_choices}
        return mapping[type]
    
    @staticmethod
    def get_permission_type_verbose(type):
        mapping = {k: v for k, v in Choice.permission_choices}
        return mapping[type]