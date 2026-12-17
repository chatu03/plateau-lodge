from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
from uuid import uuid4
from django.test import TransactionTestCase, Client, override_settings
from django.db import connections, IntegrityError, transaction
from django.core.cache import cache
from django.utils import timezone
from django.contrib.auth.models import Group, User
from .models import Booking, Room, Lodge, Event


class Shared(TransactionTestCase):
    def setUp(self):
        cache.clear()
        Lodge.objects.create(allow_requests=True)
        self.room = Room.objects.create(
            number="A", name="Test", kind="Suite", capacity=2, rate=500
        )
        self.today = timezone.localdate()
        self.data = dict(
            room=self.room.pk,
            name="Example",
            email="guest@example.test",
            start=self.today,
            end=self.today + timedelta(days=2),
            guests=2,
            key=uuid4(),
            rate="500.00",
        )
        self.url = "/api/bookings/"
        self.users = []
        self.clients = []
        for i in range(3):
            user = User.objects.create_user(
                f"u{i}@example.test", is_superuser=i == 2, is_staff=i == 2
            )
            if i == 1:
                user.groups.add(Group.objects.create(name="Reception"))
            c = Client()
            c.force_login(user)
            self.clients.append(c)
            self.users.append(user)
        self.guest, self.staff, self.admin = self.clients

    def create(self):
        response = self.guest.post(self.url, self.data)
        self.assertEqual(response.status_code, 201, response.content)
        return self.url + response.json()["ref"] + "/"

    def test_race_walkin_guest(self):
        start = Barrier(2)

        def attempt(client):
            try:
                start.wait(timeout=5)
                return client.post(self.url, dict(self.data, key=uuid4())).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(attempt, self.clients[:2])), [201, 409])
        self.assertEqual(Booking.objects.count(), 1)
        b = Booking.objects.get()
        b.pk = None
        b.ref, b.key = uuid4(), uuid4()
        with self.assertRaises(IntegrityError), transaction.atomic():
            b.save()

    def test_expiry_retry_and_updates(self):
        path = self.create()
        self.assertEqual(self.guest.post(self.url, self.data).status_code, 200)
        Booking.objects.update(expires=timezone.now() - timedelta(seconds=1))
        self.assertEqual(
            self.staff.post(
                path, {"action": "Confirmed", "reason": "late"}
            ).status_code,
            409,
        )
        self.assertEqual(self.guest.get(path).json()["status"], "Expired")
        self.data["key"] = uuid4()
        second = self.create()
        start = self.data["end"]
        self.data.update(start=start, end=start + timedelta(days=1), key=uuid4())
        self.create()
        self.assertEqual(
            self.staff.post(
                second, dict(self.data, action="Reschedule", reason="Test")
            ).status_code,
            409,
        )
        self.assertEqual(Booking.objects.filter(status="Pending").count(), 2)

    def test_journey(self):
        initial = self.admin.get("/api/revision/").json()
        path = self.create()
        self.assertNotEqual(initial, self.admin.get("/api/revision/").json())
        self.assertContains(self.staff.get("/dashboard/"), "Example")
        change = dict(
            number="A",
            name="New suite",
            kind="Suite",
            capacity=2,
            rate=900,
            description="Room",
            amenities="Desk",
            active="on",
        )
        config = f"/api/admin/rooms/{self.room.pk}/"
        self.assertEqual(self.staff.post(config, change).status_code, 403)
        self.assertEqual(self.admin.post(config, change).status_code, 200)
        self.assertContains(self.guest.get("/rooms.html"), "900.00")
        self.assertContains(self.staff.get("/dashboard/"), "900.00")
        self.assertEqual(self.guest.get(path).json()["agreed_total"], "1000.00")
        self.assertEqual(
            self.staff.post(path, dict(action="Check in")).status_code, 409
        )
        for action in ["Confirmed", "Check in"]:
            self.assertEqual(
                self.staff.post(
                    path, dict(action=action, reason="verified")
                ).status_code,
                200,
            )
        self.assertContains(self.guest.get("/dashboard/"), "In house")
        record = dict(
            action="Payment",
            date=self.today,
            amount="300",
            method="Cash",
            reference="R1",
        )
        self.assertEqual(self.staff.post(path, record).status_code, 200)
        self.assertEqual(self.staff.post(path, record).status_code, 400)
        self.assertEqual(self.guest.get(path).json()["payment_status"], "Partial")
        totals = self.admin.get("/api/reports/").json()
        self.assertEqual(totals["Arrivals"], 1)
        self.assertEqual(totals["Outstanding ZMW"], "700.00")
        self.staff.post(path, dict(action="Check out"))
        self.assertEqual(self.guest.get(path).json()["status"], "Completed")
        self.assertEqual(self.admin.get("/api/reports/").json()["Departures"], 1)

    @override_settings(LOGIN_LIMIT=1)
    def test_limits_access(self):
        self.assertEqual(Client().get(self.url).status_code, 401)
        self.assertEqual(self.guest.get("/api/reports/").status_code, 403)
        self.assertEqual(self.staff.get("/api/reports/").status_code, 403)
        self.assertEqual(
            Client(enforce_csrf_checks=True).post("/auth.html").status_code, 403
        )
        c = Client()
        c.post("/auth.html", {})
        self.assertEqual(c.post("/auth.html", {}).status_code, 429)
        cache.clear()

    def test_failure_rolls_back(self):
        from unittest.mock import patch

        with patch("desk.views.event", side_effect=RuntimeError("audit offline")):
            with self.assertRaises(RuntimeError):
                self.create()
        self.assertFalse(Booking.objects.exists())
        self.create()

    def test_cross_account_and_stale_rate(self):
        url = self.create()
        stranger = Client()
        stranger.force_login(User.objects.create_user("stranger@example.test"))
        self.assertEqual(stranger.get(url).status_code, 404)
        self.assertEqual(
            stranger.post(url, dict(action="Request cancellation")).status_code, 404
        )
        self.assertEqual(
            self.guest.post(self.url, dict(self.data, guests=1)).status_code, 409
        )
        Room.objects.update(rate=750)
        self.data.update(
            start=self.today + timedelta(days=3),
            end=self.today + timedelta(days=4),
            key=uuid4(),
        )
        self.assertEqual(self.guest.post(self.url, self.data).status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)
