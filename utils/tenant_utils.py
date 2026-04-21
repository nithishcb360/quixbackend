from django.conf import settings

def get_subdomain(request):
    if settings.DEBUG:
        return request.headers.get("X-Tenant-Id")
    # host = request.get_host()  # Gets the full domain e.g. "subdomain.quix360.ai"
    # # Split by '.' and get the first part
    # subdomain = host.split(".")[0]
    host = request.headers.get("X-Tenant-Id")  #subdomain 
    return host
