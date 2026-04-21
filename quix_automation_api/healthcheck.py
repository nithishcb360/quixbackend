import logging
from django.views.decorators.http import require_GET, require_POST,require_http_methods
from django.http import HttpResponse, HttpResponseServerError

logger = logging.getLogger("healthz")
from django.core.cache import caches
from django.db import connections
from django.core.cache.backends.memcached import BaseMemcachedCache

@require_http_methods(["GET","POST"])
def healthz(request):
        """
        Returns that the server is alive.
        """
        return HttpResponse("OK",status=200)

@require_http_methods(["GET","POST"])
def readiness(request):
    # Connect to each database and do a generic standard SQL query
    # that doesn't write any data and doesn't depend on any tables
    # being present.
    try:
        for name in connections:
            cursor = connections[name].cursor()
            cursor.execute("SELECT 1;")
            row = cursor.fetchone()
            if row is None:
                return HttpResponseServerError("db: invalid response")
    except Exception as e:
        logger.exception(e)
        return HttpResponseServerError("db: cannot connect to database.")

    # Call get_stats() to connect to each memcached instance and get it's stats.
    # This can effectively check if each is online.
    try:
        
        for cache in caches.all():
            if isinstance(cache, BaseMemcachedCache):
                stats = cache._cache.get_stats()
                if len(stats) != len(cache._servers):
                    return HttpResponseServerError("cache: cannot connect to cache.")
    except Exception as e:
        logger.exception(e)
        return HttpResponseServerError("cache: cannot connect to cache.")

    return HttpResponse("OK",status=200)