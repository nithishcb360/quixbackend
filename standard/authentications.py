from rest_framework.authentication import TokenAuthentication

from accounts.models import CustomToken


class CustomTokenAuthentication(TokenAuthentication):
    """
    Custom Token Authentication using the CustomToken model
    """

    model = CustomToken
