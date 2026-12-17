from django.conf import settings
from django.http import JsonResponse
from .service import fail, expire
from . import serialization as api
import csv
from uuid import uuid4
from datetime import date, timedelta
from django import forms
from django.contrib import messages
from django.contrib.auth import login, views as auth
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Booking, Event, Room, Lodge, Payment, User, LIVE


def role(user):
    if user.is_superuser:
        return "Admin"
    if user.is_authenticated and user.groups.filter(name="Reception").exists():
        return "Reception"
    return "Guest"


def context(r):
    return dict(
        revision=getattr(r, "initial_revision", ""),
        hold_minutes=settings.HOLD_MINUTES,
        lodge=Lodge.objects.first(),
        role=role(r.user),
        today=timezone.localdate(),
    )


class Register(UserCreationForm):
    email = forms.EmailField(max_length=150)

    class Meta:
        model = User
        fields = ["email"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError(
                "Account unavailable. Try signing in or resetting your password."
            )
        self.instance.username = email
        return email


class Login(AuthenticationForm):
    username = forms.EmailField(label="Email")

    def clean_username(self):
        return self.cleaned_data["username"].lower()


@transaction.atomic
def account(r):
    if r.user.is_authenticated:
        return redirect("/dashboard/")
    if "room" in r.GET and r.GET["room"].isdigit():
        r.session["return_room"] = r.GET["room"][:9]
        r.session["dates"] = {
            k: r.GET[k] for k in ("start", "end", "guests") if k in r.GET
        }
    signup = "signup" in r.GET
    form = Register(r.POST or None) if signup else Login(r, data=r.POST or None)
    if r.method == "POST" and form.is_valid():
        login(r, form.save() if signup else form.get_user())
        room_id = r.session.pop("return_room", None)
        if (
            role(r.user) == "Guest"
            and room_id
            and Room.objects.filter(pk=room_id, active=True).exists()
        ):
            from urllib.parse import urlencode

            return redirect(
                "/reserve/" + room_id + "/?" + urlencode(r.session.pop("dates", {}))
            )
        return redirect("/dashboard/")
    return render(r, "account.html", locals())


def home(r):
    return render(r, "home.html", dict(rooms=Room.objects.filter(active=True)[:3]))


def available(start, end):
    busy = Booking.objects.filter(status__in=LIVE, start__lt=end, end__gt=start)
    return Room.objects.filter(active=True).exclude(pk__in=busy.values("room_id"))


class Dates(forms.Form):
    start = forms.DateField(
        label="Check-in", widget=forms.DateInput(attrs={"type": "date"})
    )
    end = forms.DateField(
        label="Check-out", widget=forms.DateInput(attrs={"type": "date"})
    )
    guests = forms.IntegerField(min_value=1, initial=2)

    def clean(self):
        d = super().clean()
        if (
            d.get("start")
            and d.get("end")
            and not timezone.localdate() <= d["start"] < d["end"]
        ):
            raise forms.ValidationError(
                "Choose today or later and depart after arrival."
            )
        return d


class Search(Dates):
    kind = forms.ChoiceField(label="Room type", required=False)
    price = forms.DecimalField(label="Max ZMW per night", required=False, min_value=0)
    q = forms.CharField(label="Room or feature", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [("", "Any type")] + [
            (k, k)
            for k in Room.objects.filter(active=True)
            .values_list("kind", flat=True)
            .distinct()
        ]


def search(r):
    form = Search(r.GET or None)
    rooms = Room.objects.filter(active=True)
    if r.GET:
        if form.is_valid():
            d = form.cleaned_data
            choices = available(d["start"], d["end"]).filter(capacity__gte=d["guests"])
            rooms = choices
            if d["kind"]:
                rooms = rooms.filter(kind=d["kind"])
            if d["price"] is not None:
                rooms = rooms.filter(rate__lte=d["price"])
            if d["q"]:
                rooms = rooms.filter(
                    Q(name__icontains=d["q"]) | Q(amenities__icontains=d["q"])
                )
            if not rooms and not r.api:
                messages.info(
                    r, "No exact match. Try other dates or consider these alternatives."
                )
                rooms = choices if choices else Room.objects.filter(active=True)
                if not choices:
                    return render(
                        r, "rooms.html", dict(form=form, rooms=rooms, alternate=True)
                    )
        else:
            rooms = Room.objects.none()
    if r.api:
        if form.errors:
            return fail("Invalid search.", 400, form.errors)
        return JsonResponse({"rooms": [api.room_data(item) for item in rooms]})
    return render(r, "rooms.html", dict(form=form, rooms=rooms))


class Contact(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ["name", "email", "notes"]
        labels = {"notes": "Arrival notes (optional)"}


class Reserve(Dates, Contact):
    key = forms.UUIDField(widget=forms.HiddenInput)

    class Meta(Contact.Meta):
        fields = ["start", "end", "guests", "name", "email", "notes"]


def room(r, pk):
    item = get_object_or_404(Room, pk=pk, active=True)
    return render(r, "room.html", dict(item=item, dates=Dates(initial=r.GET.dict())))


def event(r, action, b=None, public=False):
    Event.objects.create(actor=r.user, action=action, booking=b, public=public)


@login_required
@transaction.atomic
def reserve(r, pk):
    expire()
    item = get_object_or_404(Room, pk=pk, active=True)
    staff = role(r.user) != "Guest"
    initial = {**r.GET.dict(), "key": uuid4(), "email": "" if staff else r.user.email}
    form = Reserve(r.POST or None, initial=initial)
    conflict = False
    if r.method == "POST" and form.is_valid():
        d = form.cleaned_data
        prior = Booking.objects.filter(key=d["key"]).first()
        if prior:
            if prior.owner_id != r.user.id and not staff:
                raise PermissionDenied
            if (
                prior.room_id,
                prior.start,
                prior.end,
                prior.guests,
                prior.name,
                prior.email,
                prior.notes,
            ) != (
                pk,
                d["start"],
                d["end"],
                d["guests"],
                d["name"],
                d["email"],
                d["notes"],
            ):
                if r.api:
                    return fail("Request key already used.", 409)
                messages.error(
                    r, "This form was already submitted. Start a new booking."
                )
                return redirect("/rooms.html")
            return (
                JsonResponse(api.booking_data(prior))
                if r.api
                else redirect("detail", prior.ref)
            )
        if d["guests"] > item.capacity:
            form.add_error("guests", "Too many guests for this room.")
        elif not available(d["start"], d["end"]).filter(pk=pk).exists():
            conflict = True
            form.add_error(
                None,
                "Room already reserved for these dates. Please choose another stay.",
            )
        elif r.POST.get("rate") != str(item.rate):
            conflict = True
            form.add_error(
                None, "Rate changed. Review the new total before submitting."
            )
        else:
            b = form.save(commit=False)
            b.key = d["key"]
            b.owner = None if staff else r.user
            b.room = item
            b.rate = item.rate
            b.agreed_total = b.rate * b.nights
            if not staff:
                b.expires = timezone.now() + timedelta(minutes=settings.HOLD_MINUTES)
            b.status = "Confirmed" if staff else "Pending"
            b.save()
            event(r, b.status, b, True)
            return (
                JsonResponse(api.booking_data(b), status=201)
                if r.api
                else redirect("detail", b.ref)
            )
    if r.api:
        return fail("Booking rejected.", 409 if conflict else 400, form.errors)
    return render(r, "reserve.html", locals())


def own(r):
    return (
        Booking.objects.all()
        if role(r.user) != "Guest"
        else Booking.objects.filter(owner=r.user)
    )


@login_required
def dashboard(r):
    bookings = own(r).order_by("-id")
    if role(r.user) == "Guest":
        return render(r, "guest.html", locals())
    return desk(r, bookings)


class Money(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "method", "date", "reference"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "method": forms.Select(
                choices=[
                    (m, m)
                    for m in ["Cash", "Mobile money", "Bank transfer", "Card terminal"]
                ]
            ),
        }

    def clean_reference(self):
        ref = self.cleaned_data["reference"]
        if len("".join(c for c in ref if c.isdigit())) >= 13:
            raise forms.ValidationError("Use a short receipt ID, never card details.")
        return ref

    def clean_date(self):
        if self.cleaned_data["date"] > timezone.localdate():
            raise forms.ValidationError("Future payment date.")
        return self.cleaned_data["date"]


@login_required
@transaction.atomic
def detail(r, ref):
    expire()
    b = get_object_or_404(own(r), ref=ref)
    staff = role(r.user) != "Guest"
    history = b.event_set.all()
    if not staff:
        history = history.filter(public=True)
    contact = Contact(instance=b)
    money = Money(initial={"date": timezone.localdate()})
    if r.method == "POST":
        action = r.POST.get("action")
        reason = r.POST.get("reason", "").strip()[:180]
        now = timezone.now()
        today = timezone.localdate()
        error = (
            "This action is unavailable. Check the dates, status and room readiness."
        )
        room = b.room
        if (
            action == "Request cancellation"
            and not staff
            and b.cancellable
            and not b.requested
        ):
            b.requested = True
            b.save()
            event(r, "Cancellation requested", b, True)
            return (
                JsonResponse(api.booking_data(b)) if r.api else redirect("detail", ref)
            )
        if not staff:
            if action == "Request cancellation":
                if r.api:
                    return fail("Cancellation unavailable.", 409)
                messages.error(
                    r, "This reservation is no longer eligible for a request."
                )
                return (
                    JsonResponse(api.booking_data(b))
                    if r.api
                    else redirect("detail", ref)
                )
            raise PermissionDenied
        if action == "Reschedule":
            dates = Dates(r.POST)
            if dates.is_valid() and reason and b.status in LIVE[:2]:
                d = dates.cleaned_data
                conflict = (
                    room.booking_set.exclude(pk=b.pk)
                    .filter(status__in=LIVE, start__lt=d["end"], end__gt=d["start"])
                    .exists()
                )
                amount = (d["end"] - d["start"]).days * b.rate
                if not conflict and d["guests"] <= room.capacity and amount >= b.paid:
                    before = f"{b.start} to {b.end}"
                    b.start, b.end, b.guests, b.agreed_total = (
                        d["start"],
                        d["end"],
                        d["guests"],
                        amount,
                    )
                    b.save()
                    event(
                        r, f"Rescheduled from {before} to {b.start} – {b.end}", b, True
                    )
                    event(r, reason, b)
                    return (
                        JsonResponse(api.booking_data(b))
                        if r.api
                        else redirect("detail", ref)
                    )
            if r.api:
                return fail(
                    "Check dates, capacity, reason and payments.", 409, dates.errors
                )
            messages.error(
                r, "Cannot reschedule. Check availability, guest count and payments."
            )
        elif action == "Update contact":
            contact = Contact(r.POST, instance=b)
            if contact.is_valid():
                contact.save()
                event(r, "Contact corrected", b)
                return (
                    JsonResponse(api.booking_data(b))
                    if r.api
                    else redirect("detail", ref)
                )
        elif action in ["Payment", "Refund"]:
            refund = action == "Refund"
            if refund and not r.user.is_superuser:
                raise PermissionDenied
            money = Money(r.POST)
            if money.is_valid():
                m = money.save(commit=False)
                if not refund and b.status not in [
                    "Confirmed",
                    "In house",
                    "Completed",
                ]:
                    money.add_error(
                        None, "Confirm the booking before recording payment."
                    )
                elif not 0 < m.amount <= (b.paid if refund else b.balance):
                    money.add_error(
                        "amount", "Check amount against the recorded balance."
                    )
                elif refund and (not reason or b.status != "Cancelled"):
                    money.add_error(None, "Cancel first and give a refund reason.")
                else:
                    if refund:
                        m.amount = -m.amount
                    m.booking = b
                    m.staff = r.user
                    m.save()
                    event(r, f"{action} {m.amount} {m.reference} {reason}", b)
                    return (
                        JsonResponse(api.booking_data(b))
                        if r.api
                        else redirect("detail", ref)
                    )
        else:
            status = None
            if (
                action in ["Confirmed", "Declined"]
                and b.status == "Pending"
                and reason
                and b.expires > now
            ):
                status = action
            elif action == "Cancelled" and b.cancellable and reason:
                status = action
            elif (
                action == "Check in"
                and b.status == "Confirmed"
                and room.ready
                and b.start <= today < b.end
                and not room.booking_set.filter(status="In house").exists()
            ):
                status = "In house"
                b.arrived = now
            elif action == "Check out" and b.status == "In house":
                status = "Completed"
                b.departed = now
                room.ready = False
                room.save()
            if status:
                b.status = status
                b.requested = (
                    False if status in ["Cancelled", "Declined"] else b.requested
                )
                b.save()
                event(r, status, b, True)
                if reason:
                    event(r, reason, b)
                return (
                    JsonResponse(api.booking_data(b))
                    if r.api
                    else redirect("detail", ref)
                )
            messages.error(r, error)
    if r.api:
        errors = contact.errors or money.errors
        return fail(error, 400 if errors else 409, errors)
    return render(r, "detail.html", locals())


def desk(r, bookings):
    today = timezone.localdate()
    try:
        day = date.fromisoformat(r.GET.get("day", ""))
    except ValueError:
        day = today
    rooms = Room.objects.filter(active=True)
    arrivals = bookings.filter(start=today, status="Confirmed")
    departures = bookings.filter(end=today, status="In house")
    occupied = bookings.filter(status="In house")
    pending = bookings.filter(status="Pending")
    cleaning = rooms.filter(ready=False)
    calendar = bookings.filter(start__lte=day, end__gte=day, status__in=LIVE)
    q = r.GET.get("q", "")
    if q:
        bookings = bookings.filter(
            Q(name__icontains=q)
            | Q(email__icontains=q)
            | Q(ref__icontains=q.replace("-", ""))
            | Q(room__number__icontains=q)
        )
    status = r.GET.get("status")
    if status:
        bookings = bookings.filter(status=status)
    statuses = LIVE + ["Cancelled", "Declined", "Completed"]
    return render(r, "desk.html", locals())


@login_required
@require_POST
@transaction.atomic
def ready(r, pk):
    if role(r.user) == "Guest":
        raise PermissionDenied
    room = get_object_or_404(Room, pk=pk, ready=False)
    room.ready = True
    room.save()
    event(r, f"{room} cleaned and ready")
    return JsonResponse({"ready": True}) if r.api else redirect("/dashboard/")


@login_required
def reports(r):
    if not r.user.is_superuser:
        raise PermissionDenied
    today = timezone.localdate()
    try:
        start = date.fromisoformat(r.GET.get("start", today.replace(day=1).isoformat()))
        end = date.fromisoformat(r.GET.get("end", today.isoformat()))
        if end < start or end.year >= 9999:
            raise ValueError
    except ValueError:
        if r.api:
            return fail("Invalid reporting period.")
        messages.error(r, "Invalid reporting period.")
        return redirect("/dashboard/")
    stop = end + timedelta(days=1)
    stays = Booking.objects.filter(status__in=["In house", "Completed"])
    nights = sum(
        max(
            0,
            (
                min(
                    stop,
                    (
                        b.departed.astimezone(timezone.get_current_timezone()).date()
                        if b.departed
                        else min(today + timedelta(days=1), b.end)
                    ),
                )
                - max(start, timezone.localdate(b.arrived))
            ).days,
        )
        for b in stays
    )
    sellable = Room.objects.filter(active=True).count() * (stop - start).days
    payments = Payment.objects.filter(date__range=(start, end))
    bookings = Booking.objects.filter(
        start__range=(start, end), status__in=LIVE[1:] + ["Completed"]
    )
    totals = {
        "Arrivals": stays.filter(arrived__date__range=(start, end)).count(),
        "Departures": stays.filter(departed__date__range=(start, end)).count(),
        "Occupied nights": nights,
        "Sellable nights": sellable,
        "Occupancy %": round(100 * nights / sellable, 1) if sellable else "—",
        "Net received ZMW": sum(m.amount for m in payments),
        "Expected ZMW": sum(b.total for b in bookings),
        "Outstanding ZMW": sum(max(0, b.balance) for b in bookings),
    }
    if r.api:
        return JsonResponse(totals)
    if "csv" in r.GET:
        res = HttpResponse(
            content_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=report.csv"},
        )
        csv.writer(res).writerows(totals.items())
        return res
    q = r.GET.get("q", "")
    events = Event.objects.filter(
        Q(action__icontains=q)
        | Q(actor__username__icontains=q)
        | Q(booking__ref__icontains=q.replace("-", ""))
    ).order_by("-id")[:100]
    return render(r, "reports.html", locals())


@login_required
@transaction.atomic
def team(r):
    if not r.user.is_superuser:
        raise PermissionDenied
    from django.contrib.auth.models import Group
    from django.contrib.auth.forms import PasswordResetForm

    group, _ = Group.objects.get_or_create(name="Reception")
    people = group.user_set.filter(is_superuser=False)
    if r.method == "POST":
        if "email" in r.POST:
            email = forms.EmailField(max_length=150)
            try:
                address = email.clean(r.POST["email"]).lower()
            except forms.ValidationError:
                address = ""
            if not address or User.objects.filter(username__iexact=address).exists():
                messages.error(r, "Enter a unique email.")
                return redirect("/team/")
            person = User.objects.create_user(address, address, uuid4().hex)
            person.groups.add(group)
            op = "Invited"
        else:
            person = get_object_or_404(people, pk=r.POST.get("person"))
            op = r.POST.get("op")
            if op == "Disable":
                person.is_active = False
                person.set_unusable_password()
            elif op == "Reset":
                person.is_active = True
                person.set_password(uuid4().hex)
            else:
                raise PermissionDenied
            person.save()
        if person.is_active:
            f = PasswordResetForm({"email": person.email})
            if f.is_valid():
                f.save(
                    request=r,
                    use_https=r.is_secure()
                    or bool(r.META.get("HTTP_X_FORWARDED_PROTO")),
                )
        event(r, f"{op} · {person.username}")
        messages.success(r, "Staff access updated.")
        return redirect("/team/")
    return render(r, "team.html", locals())
