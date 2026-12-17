from django.test import TestCase
from django.contrib.auth.models import Group
from .models import *
from datetime import timedelta


class Flow(TestCase):
    def setUp(self):
        Lodge.objects.create(allow_requests=True)
        self.guest = User.objects.create_user("guest@test.com")
        self.clerk = User.objects.create_user("desk@test.com")
        self.clerk.groups.add(Group.objects.create(name="Reception"))
        self.admin = User.objects.create_superuser("boss@test.com")
        self.room = Room.objects.create(name="Room", capacity=2, rate=600, number="1")
        self.day = timezone.localdate()
        self.data = dict(
            name="Guest",
            email="guest@test.com",
            start=self.day,
            end=self.day + timedelta(days=2),
            guests=2,
            key=uuid4(),
            rate="600.00",
        )
        self.client.force_login(self.guest)
        self.url = "/reserve/1/"

    def book(self):
        result = self.client.post(self.url, self.data)
        self.assertEqual(result.status_code, 302, result.content[:100])
        return result.url

    def test_booking(self):
        url = self.book()
        self.assertEqual(self.book(), url)
        self.assertEqual(Booking.objects.count(), 1)
        self.assertContains(self.client.get(url), "1200")
        self.assertContains(
            self.client.post(self.url, dict(self.data, key=uuid4())), "already reserved"
        )
        for bad in [
            dict(start=self.day - timedelta(days=1)),
            dict(end=self.day),
            dict(guests=3),
        ]:
            self.client.post(self.url, dict(self.data, key=uuid4(), **bad))
        self.assertEqual(Booking.objects.count(), 1)
        self.data.update(
            start=self.data["end"], end=self.day + timedelta(days=3), key=uuid4()
        )
        self.book()
        self.client.force_login(User.objects.create_user("other"))
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_roles(self):
        url = self.book()
        self.assertEqual(
            self.client.post(url, {"action": "Confirmed", "reason": "x"}).status_code,
            403,
        )
        for u in [self.guest, self.clerk]:
            self.client.force_login(u)
            for page in ["/team/", "/reports/", "/reports/?csv=1"]:
                self.assertEqual(self.client.get(page).status_code, 403)
            self.assertEqual(self.client.get("/manage/desk/room/").status_code, 302)
        self.assertEqual(self.client.post(url, {"action": "Refund"}).status_code, 403)

    def test_stay(self):
        url = self.book()
        self.client.force_login(self.clerk)

        def act(a, **kw):
            return self.client.post(url, dict(action=a, **kw))

        act("Check in")
        self.assertEqual(Booking.objects.get().status, "Pending")
        act("Confirmed", reason="Approved")
        Room.objects.update(ready=False)
        act("Check in")
        self.assertEqual(Booking.objects.get().status, "Confirmed")
        self.client.post("/ready/1/")
        act("Check in")
        self.assertEqual(Booking.objects.get().status, "In house")
        act("Payment", date=self.day, amount=400, method="Cash", reference="test")
        self.assertEqual(Booking.objects.get().balance, 800)
        act("Check out")
        self.assertFalse(Room.objects.get().ready)
        self.client.post("/ready/1/")
        self.assertTrue(Room.objects.get().ready)
        self.client.force_login(self.admin)
        report = self.client.get("/reports/?csv=1")
        for line in [
            "Net received ZMW,400",
            "Outstanding ZMW,800",
            "Departures,1",
            "Arrivals,1",
        ]:
            self.assertContains(report, line)

    def test_cancellation(self):
        url = self.book()
        Lodge.objects.update(allow_requests=False)
        self.client.post(url, dict(action="Request cancellation"))
        self.assertFalse(Booking.objects.get().requested)
        Lodge.objects.update(allow_requests=True)
        self.client.post(url, dict(action="Request cancellation"))
        self.assertTrue(Booking.objects.get().requested)
        self.client.force_login(self.clerk)
        self.client.post(url, dict(action="Cancelled", reason="Guest request"))
        self.assertEqual(Booking.objects.get().status, "Cancelled")
        self.data.update(key=uuid4())
        self.book()
        self.assertEqual(Booking.objects.last().status, "Confirmed")

    def test_signup(self):
        self.client.logout()
        self.client.post(
            "/auth.html?signup",
            dict(
                email="hello@example.org",
                password1="Water-frog_54a",
                password2="Water-frog_54a",
                is_superuser=True,
            ),
        )
        self.assertContains(self.client.get("/dashboard/"), "My stays")
        self.assertFalse(User.objects.get(username="hello@example.org").is_staff)

    def test_room_update(self):
        self.client.force_login(self.admin)
        res = self.client.post(
            "/manage/desk/room/1/change/",
            dict(
                number="1",
                name="Garden",
                capacity=2,
                rate="800",
                kind="Suite",
                description="Sample",
                amenities="Desk",
                active="on",
                **{"photo_set-TOTAL_FORMS": 0, "photo_set-INITIAL_FORMS": 0}
            ),
        )
        self.assertEqual(res.status_code, 302)
        self.client.force_login(self.clerk)
        self.assertContains(self.client.get("/dashboard/"), "Garden")
        self.client.force_login(self.guest)
        self.assertContains(self.client.get("/rooms.html"), "Garden")

    def test_staff_invite_and_disable(self):
        self.client.force_login(self.admin)
        self.client.post("/team/", {"email": "new@example.org"})
        user = User.objects.get(username="new@example.org")
        self.assertTrue(user.groups.filter(name="Reception").exists())
        self.client.post("/team/", {"person": user.pk, "op": "Disable"})
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())

    def test_signup_keeps_dates(self):
        self.client.logout()
        self.client.get("/auth.html?room=1&start=2030-02-01&end=2030-02-04&guests=2")
        response = self.client.post(
            "/auth.html?signup",
            dict(
                email="plan@example.org",
                password1="Water-frog_54a",
                password2="Water-frog_54a",
            ),
        )
        self.assertIn("/reserve/1/?start=2030-02-01", response.url)
        self.assertContains(self.client.get(response.url), 'value="2030-02-04"')
