from hashlib import sha256
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q
from .models import Booking, Event


def fail(message, status=400, fields=None):
    return JsonResponse(
        {"error": {"message": message, "fields": fields or {}}}, status=status
    )


def expire():
    due = Booking.objects.filter(status="Pending", expires__lte=timezone.now())
    if not due.exists():
        return
    with transaction.atomic():
        for b in due:
            b.status = "Expired"
            b.requested = False
            b.save(update_fields=["status", "requested"])
            Event.objects.create(
                booking=b, actor=None, action="Hold expired", public=True
            )


def revision(user):
    events = Event.objects.all()
    if not user.is_authenticated or not (
        user.is_superuser or user.groups.filter(name="Reception").exists()
    ):
        events = events.filter(Q(booking__isnull=True) | Q(public=True))
    latest = events.order_by("-pk").values_list("pk", flat=True).first()
    return sha256(f"{user.pk}:{latest}".encode()).hexdigest()[:20]


def throttle(request):
    if request.method != "POST":
        return False
    auth = request.path.startswith(("/auth.html", "/accounts/", "/manage/login"))
    limit = settings.LOGIN_LIMIT if auth else 120
    identity = request.META.get("REMOTE_ADDR", "") if auth else str(request.user.pk)
    key = f"limit:{auth}:{identity}"
    if cache.add(key, 1, timeout=60):
        return False
    try:
        return cache.incr(key) > limit
    except ValueError:
        return False


class Service:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, r):
        if r.path.startswith(("/css/", "/images/", "/js/", "/static/", "/photos/")):
            return self.get_response(r)
        r.api = r.path.startswith("/api/")
        if throttle(r):
            response = fail("Too many requests. Retry in one minute.", 429)
            response["Retry-After"] = "60"
            return response
        expire()
        if (
            r.api
            and not r.user.is_authenticated
            and r.path not in ["/api/rooms/", "/api/revision/"]
        ):
            return fail("Sign in first.", 401)
        if not r.api and r.method == "GET":
            r.initial_revision = revision(r.user)
        response = self.get_response(r)
        if (
            r.api
            and response.status_code >= 400
            and not response.get("Content-Type", "").startswith("application/json")
        ):
            response = fail(
                {
                    403: "Permission denied.",
                    404: "Not found.",
                    405: "Method not allowed.",
                }.get(response.status_code, "Unable to process request."),
                response.status_code,
            )
        response["Cache-Control"] = "private, no-store"
        return response
