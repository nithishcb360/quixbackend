import logging
import json
from django.core.exceptions import FieldError, ObjectDoesNotExist, PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from django.db.models import Q

from testapp.models import Project
from utils.drf_exception import CustomNotFound

logger = logging.getLogger(__name__)


def log_and_respond(exception, message, status_code, additional_data=None):
    """
    Helper function to log the exception and return a consistent error response.
    """
    logger.exception(message)
    response_data = {
        "status": status_code,
        "data": None,
        "errors": [message],
        "message": message,
    }
    if additional_data:
        response_data.update(additional_data)
    return Response(response_data, status=status_code)


def exception_handler():
    def decorator(func):
        def wrap(request, *args, **kwargs):
            try:
                return func(request, *args, **kwargs)

            except APIException as ex:
                # return log_and_respond(ex, "APIException occurred", 400)
                raise ex
            except ValidationError as ex:
                raise ex
                # return log_and_respond(ex, "ValidationError occurred", 400)
            except ProtectedError as ex:
                return log_and_respond(
                    ex,
                    "Unable to delete protected object.",
                    400,
                    {
                        "errors": [
                            "Cannot delete object as it is referenced through protected keys."
                        ]
                    },
                )
            except IntegrityError as ex:
                return log_and_respond(ex, "Duplicate object or integrity error.", 400)
            except ZeroDivisionError as ex:
                return log_and_respond(ex, "Division by zero error", 400)
            except Http404 as ex:
                return log_and_respond(
                    ex, "The object you requested could not be found.", 404
                )
            except PermissionDenied as ex:
                return log_and_respond(
                    ex, "Permission Denied", 403, {"permission": False}
                )
            except json.JSONDecodeError as js:
                return log_and_respond(js, "Invalid JSON, Please check the data.", 400)
            except (NameError, FieldError) as ex:
                return log_and_respond(ex, "Name or field error", 500)
            except (KeyError, AttributeError) as ex:
                return log_and_respond(ex, "KeyError or AttributeError error", 500)
            except ObjectDoesNotExist as ex:
                return log_and_respond(
                    ex, "The object you requested could not be found.", 404
                )
            except Exception as ex:
                # General exception handler
                return log_and_respond(
                    ex, "Something went wrong, Please contact administrator!", 500
                )

        return wrap

    return decorator


def transactional_handler(msg="saving records"):
    def doc(func):
        def wrap(request, *args, **kwargs):
            try:
                with transaction.atomic():
                    return func(request, *args, **kwargs)
            except ValidationError as ex:
                logger.exception(f"Validation error during {msg}.")
                raise ex
            except (KeyError, AttributeError) as ex:
                logger.exception(f"KeyError or AttributeError occurred during {msg}.")
                raise ex
            except Exception as ex:
                logger.exception(f"Error occurred while {msg}.")
                raise ex

        return wrap

    return doc


# def error_handler():
#     def doc(func):
#         def wrap(request, *args, **kwargs):
#             try:
#                 return func(request, *args, **kwargs)

#             except APIException as v:
#                 logger.exception("validation error.")
#                 raise v
#             except ValidationError as v:
#                 raise v
#             except ProtectedError as p:
#                 logger.exception("Unable to delete protected object.")
#                 resp_data = {
#                     "errors": [
#                         "Cannot delete object is referenced through protected keys. "
#                     ],
#                 }
#                 return Response(
#                     resp_data,
#                     status=400,
#                 )
#             except IntegrityError as i:
#                 logger.exception("Duplicate object.")
#                 resp_data = {
#                     "code": 400,
#                     "message": "Something went wrong, please contact administrator. ",
#                 }
#                 return Response(
#                     resp_data,
#                     status=400,
#                 )
#             except ZeroDivisionError as z:
#                 logger.exception("Division by zero error")
#                 resp_data = {
#                     "code": 400,
#                     "message": "Something went wrong, please contact administrator. ",
#                 }
#                 return Response(
#                     resp_data,
#                     status=400,
#                 )
#             except Http404 as h:
#                 logger.exception("Invalid PK")
#                 resp_data = {
#                     "errors": ["No record found."],
#                 }
#                 return Response(
#                     resp_data,
#                     status=404,
#                 )
#             except PermissionDenied as p:
#                 logger.exception("PermissionDenied")
#                 resp_data = {
#                     "errors": ["You don't have permission to access this resource."],
#                     "permission": False,
#                 }
#                 return Response(
#                     resp_data,
#                     status=403,
#                 )
#             except (NameError, FieldError) as Nm:
#                 logger.exception("Name or field error")
#                 resp_data = {
#                     "errors": ["Something went wrong, Please contact administrator!"],
#                 }
#                 return Response(
#                     resp_data,
#                     status=500,
#                 )
#             except (KeyError, AttributeError) as ky:
#                 logger.exception("KeyError or AttributeError error")
#                 resp_data = {
#                     "errors": ["Something went wrong, Please contact administrator!"],
#                 }
#                 return Response(
#                     resp_data,
#                     status=500,
#                 )
#             except Exception as ex:
#                 logger.exception("Something went wrong, Please contact administrator!")
#                 resp_data = {
#                     "errors": ["Something went wrong, Please contact administrator!"],
#                 }
#                 return Response(
#                     resp_data,
#                     status=500,
#                 )

#         return wrap

#     return doc


def try_save_handler(msg="saving records"):
    def doc(func):
        def wrap(request, *args, **kwargs):
            try:
                with transaction.atomic():
                    return func(request, *args, **kwargs)
            except ValidationError as v:
                logger.exception("validation error.")
                raise v
            except (KeyError, AttributeError) as ky:
                logger.exception("KeyError or AttributeError error")
                raise ky
            except Exception as e:
                logger.exception(f"Error Occured while {msg}")
                raise e

        return wrap

    return doc


class TenantRequiredException(APIException):
    status_code = 400
    default_detail = "Tenant-Slug header is missing."
    default_code = "missing_tenant_slug"


# def ensure_user_has_permission(permission):
def check_permission(permission):
    def doc(func):
        def wrap(self, request, *args, **kwargs):
            user = self.request.user
            # Super User Not Need Any Permission
            if user.is_superuser:
                return func(self, request, *args, **kwargs)

            if not user.has_perm(permission):
                raise PermissionDenied(
                    "You don't have permission to access this resource."
                )
            project_id = kwargs.get("project_id", None)
            if project_id:
                if not user.groups.filter(
                    name__in=["hostadmin", f"{request.tenant_sub_domain}-admin"]
                ).exists():
                    tenant_id = getattr(request, "tenant_id", None)
                    today = timezone.now()
                    
                    query_filter = (
                        Q(id=project_id) &
                        Q(tenant_id=tenant_id) &
                        Q(project_members__member_id=user.id) &
                        Q(project_members__start_date__lte=today) &
                        (Q(project_members__end_date__gte=today) | Q(project_members__end_date__isnull=True))
                    )
                    try:
                        Project.objects.get(query_filter)
                    except Project.DoesNotExist:
                        raise PermissionDenied(
                            "You don't have permission to access this Project."
                        )

            return func(self, request, *args, **kwargs)

        return wrap

    return doc
