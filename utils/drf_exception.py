import logging

from requests.exceptions import ConnectionError
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

from utils.custom_messages import ErrorMessage

from .response import APIViewResponseMixin

# Logger setup
logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Custom exception handler to intercept and format error responses.
    """
    response = exception_handler(exc, context)
    response_mixin = APIViewResponseMixin()

    if response and response.data:
        # Handle specific HTTP error codes with custom messages
        if response.status_code == status.HTTP_401_UNAUTHORIZED:
            return response_mixin.failure_response(
                errors=response.data,
                message=ErrorMessage.UNAUTHORIZED_ERROR,
                status=status.HTTP_401_UNAUTHORIZED,
            )

        elif response.status_code == status.HTTP_404_NOT_FOUND:
            error_message = "Not found."
            return response_mixin.failure_response(
                errors=response.data,
                message=error_message,
                status=status.HTTP_404_NOT_FOUND,
            )

        elif response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
            error_message = (
                f"Method Not Allowed: The method is not allowed for the requested URL."
            )
            return response_mixin.failure_response(
                errors=response.data,
                message=error_message,
                status=status.HTTP_405_METHOD_NOT_ALLOWED,
            )

        elif response.status_code == status.HTTP_406_NOT_ACCEPTABLE:
            return response_mixin.failure_response(
                errors=response.data,
                message=ErrorMessage.NOT_ACCEPTABLE_406,
                status=status.HTTP_406_NOT_ACCEPTABLE,
            )

        elif response.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE:
            return response_mixin.failure_response(
                errors=response.data,
                message=ErrorMessage.UNSUPPORTED_MEDIA_TYPE_415,
                status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            )

        # Default response if none of the above conditions are met
        return response_mixin.failure_response(
            errors=response.data, message="", status=response.status_code
        )

    # Handle specific exception for ConnectionError
    if isinstance(exc, ConnectionError):
        logger.error(f"ConnectionError: {exc} - Context: {context}")
        return response_mixin.failure_response(
            errors=response.data,
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            message=ErrorMessage.CONNECTION_ERROR,
        )

    # Handle unhandled exceptions
    logger.error(f"Unhandled Error: {exc} - Context: {context}")
    return response_mixin.failure_response(
        errors=response.data if response else [],
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message=ErrorMessage.INTERNAL_SERVER_ERROR,
    )


class SubdomainNotFound(APIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Subdomain not found"
    default_code = "subdomain_not_found"

class CustomNotFound(Exception):
    def __init__(self, message="The requested resource was not found.", *args):
        self.message = message
        super().__init__(self.message, *args)
