"""Keep the hosted demo read-only.

Visitors may log in, log out and switch language. Every other POST, PUT,
PATCH or DELETE is turned away: forms go back to the page they came from
with a warning, and background requests (such as drag-to-reorder) get a
403 so the page puts things back.
"""

from django.contrib import messages
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import Resolver404, resolve

SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
ALLOWED_VIEWS = {"login", "logout", "set_language"}
MESSAGE = "This is a read-only demo, so changes are not saved."


class ReadOnlyDemoMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in SAFE_METHODS or self.allowed(request):
            return self.get_response(request)
        if self.wants_json(request):
            return JsonResponse({"error": MESSAGE}, status=403)
        messages.warning(request, MESSAGE)
        return HttpResponseRedirect(request.get_full_path())

    def allowed(self, request):
        try:
            return resolve(request.path_info).url_name in ALLOWED_VIEWS
        except Resolver404:
            return False

    def wants_json(self, request):
        return (
            request.path_info.endswith("/pulse-reorder/")
            or request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or "application/json" in request.headers.get("Accept", "")
        )
