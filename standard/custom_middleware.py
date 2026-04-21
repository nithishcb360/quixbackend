from django.http import HttpResponsePermanentRedirect


class AppendSlashMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.endswith("/"):
            if self.is_valid_method(request.method):
                return self.append_slash_and_redirect(request)

        response = self.get_response(request)
        return response

    def is_valid_method(self, method):
        """
        Define the methods for which the trailing slash should be appended.
        By default, we handle GET, POST, PUT, DELETE, and PATCH requests.
        """
        return method in ["GET", "POST", "PUT", "DELETE", "PATCH"]

    def append_slash_and_redirect(self, request):
        # Append the slash to the URL
        new_url = request.path + "/"
        return HttpResponsePermanentRedirect(new_url,  status=308)
