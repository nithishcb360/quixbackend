from channels.db import database_sync_to_async
from rest_framework.exceptions import AuthenticationFailed

from standard.authentications import CustomTokenAuthentication

# https://medium.com/@josephmiracle119/authentication-in-websocket-with-django-and-django-rest-framework-drf-50406ef95f3c


class TokenAuthMiddleware:
    def __init__(self, app):
        # Store the ASGI application
        self.app = app

    async def __call__(self, scope, receive, send):
        token_key = self.get_token_from_scope(scope)
        print(token_key)
        if token_key:
            
            # Use await to get the user asynchronously
            user = await self.get_user(token_key)
            if not user:
                scope["error"] = "Invalid token"

            scope["user"] = user

        else:
            scope["error"] = "provide an auth token"
            scope["user"] = None
        # Proceed with the request
        return await self.app(scope, receive, send)
    
    def get_token_from_scope(self, scope):
        headers = dict(scope["headers"])
        token_key = headers.get(b"authorization")

        if token_key:
            token_key = token_key.decode().split(" ")[1]
            return token_key
        else:
            return None

    @database_sync_to_async
    def get_user(self, token_key):
        try:

            user, _ = CustomTokenAuthentication().authenticate_credentials(token_key)
        except AuthenticationFailed as e:
            return None
        except Exception as e:
            return None

        return user
