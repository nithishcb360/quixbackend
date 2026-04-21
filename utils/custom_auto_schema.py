from drf_yasg.inspectors import SwaggerAutoSchema

class CustomAutoSchema(SwaggerAutoSchema):
    def get_operation(self, operation_keys):
        operation = super().get_operation(operation_keys)
        excluded_views = [
            'EmailUserLogin', 
            'ForgotPasswordView',
            "VerfyForgotPasswordOTPView" 

        ]
        view_class_name = self.view.__class__.__name__
        if view_class_name not in excluded_views:
            # Add the X-Tenant-Id header globally
            operation['parameters'].append({
                'name': 'X-Tenant-Id',
                'in': 'header',
                'description': 'Tenant ID for multi-tenancy',
                'required': True,  
                'type': 'string',
            })
        
        return operation