from django.http import JsonResponse
from django.db import transaction
from django.views.decorators.http import require_http_methods, require_GET
from django.forms import modelform_factory
from . import views
from .serialization import room_data, booking_data
from .models import Room
from .service import fail, revision


def version(request):
    return JsonResponse({"revision": revision(request.user)})


@require_http_methods(["GET", "POST"])
def bookings(r):
    if r.method == "GET":
        return JsonResponse({"bookings": [booking_data(b) for b in views.own(r)]})
    room = r.POST.get("room", "")
    if not room.isascii() or not room.isdigit() or len(room) > 15:
        return fail("Invalid room.")
    return views.reserve(r, int(room))


@require_http_methods(["GET", "POST"])
def stay(r, ref):
    if r.method == "POST":
        return views.detail(r, ref)
    b = views.get_object_or_404(views.own(r), ref=ref)
    events = b.event_set.all()
    if views.role(r.user) == "Guest":
        events = events.filter(public=True)
    return JsonResponse(
        {**booking_data(b), "history": list(events.values("at", "action"))}
    )


@require_http_methods(["POST"])
@transaction.atomic
def configure(r, pk=None):
    if not r.user.is_superuser:
        return fail("Admin only.", 403)
    room = views.get_object_or_404(Room, pk=pk) if pk else None
    form = modelform_factory(Room, exclude=["ready", "sample"])(r.POST, instance=room)
    if not form.is_valid():
        return fail("Invalid room.", 400, form.errors)
    item = form.save()
    views.event(r, f"{item} · " + ", ".join(form.changed_data))
    return JsonResponse(room_data(item))
