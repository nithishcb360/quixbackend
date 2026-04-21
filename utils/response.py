from rest_framework import status
from rest_framework.response import Response


class APIViewResponseMixin:
    """
    Mixin to customize the response format
    """

    SUCCESS = "success"
    FAILURE = "error"

    @classmethod
    def success_response(cls, data=None, message=None, status=status.HTTP_200_OK):
        """
        Returns Success Response
        """
        response_data = {"status": cls.SUCCESS}
        if message is not None:
            response_data["message"] = message
        if data is not None:
            response_data["data"] = data
        return Response(response_data, status=status)

    @classmethod
    def failure_response(
        cls, errors=None, data=None, message=None, status=status.HTTP_400_BAD_REQUEST
    ):
        """
        Returns Failure Response
        """
        response_data = {
            #   "status_code": status,
            "status": cls.FAILURE,
            "data": data,
        }
        if message is not None:
            response_data["message"] = message
        if errors:
            formatted_error = errors.copy()
            for field, error in errors.items():
                for item in error:
                    if isinstance(item, dict):  # Checking for nested dictionaries
                        nested_errors = formatted_error.pop(field, None)
                        if nested_errors:  # Proceed only if there are nested errors
                            formatted_error.update(
                                format_serializer_errors(
                                    errors=nested_errors, base_field=field
                                )
                            )

            # response_data["errors"] = errors
            response_data["errors"] = formatted_error

        return Response(response_data, status=status)


# Multi Serializer Error Formating
def format_serializer_errors(errors=None, base_field=None):
    formatted_errors = {}
    for index, error_dict in enumerate(errors):
        if isinstance(error_dict, dict):
            for field, error_list in error_dict.items():
                if base_field is not None:
                    formatted_errors[f"{base_field}.{index}.{field}"] = error_list
                else:
                    formatted_errors[f"{field}.{index}"] = error_list
    return formatted_errors
