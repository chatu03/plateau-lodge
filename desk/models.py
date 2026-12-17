from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.utils import timezone
from uuid import uuid4


class Lodge(models.Model):
    address = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    directions = models.URLField(blank=True)
    amenities = models.TextField(blank=True)
    policy = models.TextField(blank=True)
    cancellation = models.TextField(blank=True)
    allow_requests = models.BooleanField(default=False)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return "Guesthouse settings"


class Room(models.Model):
    number = models.CharField(max_length=15, unique=True)
    name = models.CharField(max_length=70)
    kind = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    rate = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(1)]
    )
    description = models.TextField()
    amenities = models.TextField()
    active = models.BooleanField(default=True)
    ready = models.BooleanField(default=True)
    sample = models.CharField(max_length=100, blank=True, editable=False)

    def __str__(self):
        return f"{self.number} · {self.name}"

    def clean(self):
        if (
            self.pk
            and not self.active
            and self.booking_set.filter(status__in=LIVE).exists()
        ):
            raise ValidationError(
                "Resolve active stays and requests before deactivating this room."
            )

    @property
    def cover(self):
        photo = self.photo_set.first()
        return photo.image.url if photo else self.sample


class Photo(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    image = models.ImageField()

    def clean(self):
        if self.image and (
            self.image.size > 5000000 or self.image.width * self.image.height > 16000000
        ):
            raise ValidationError("Use an image under 5 MB and 16 megapixels.")

    def save(self, *a, **kw):
        if not self.image._committed:
            from PIL import Image, ImageOps
            from io import BytesIO
            from django.core.files.base import ContentFile

            im = ImageOps.exif_transpose(Image.open(self.image)).convert("RGB")
            im.thumbnail((1800, 1800))
            buf = BytesIO()
            im.save(buf, "WEBP")
            self.image.save(
                uuid4().hex + ".webp", ContentFile(buf.getvalue()), save=False
            )
        super().save(*a, **kw)


LIVE = ["Pending", "Confirmed", "In house"]


class Booking(models.Model):
    ref = models.UUIDField(default=uuid4, unique=True)
    key = models.UUIDField(unique=True)
    owner = models.ForeignKey(User, null=True, on_delete=models.PROTECT)
    room = models.ForeignKey(Room, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    notes = models.CharField(max_length=500, blank=True)
    start = models.DateField()
    end = models.DateField()
    guests = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(default="Pending", max_length=25)
    agreed_total = models.DecimalField(max_digits=16, decimal_places=2)
    expires = models.DateTimeField(null=True, db_index=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end__gt=models.F("start"), guests__gt=0, rate__gt=0),
                name="valid_stay",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=LIVE + ["Completed", "Cancelled", "Expired", "Declined"]
                ),
                name="known_status",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="Pending") | models.Q(expires__isnull=False),
                name="pending_has_deadline",
            ),
        ]
        indexes = [
            models.Index(fields=["room", "status", "start", "end"], name="room_dates")
        ]

    requested = models.BooleanField(default=False)
    arrived = models.DateTimeField(null=True)
    departed = models.DateTimeField(null=True)

    @property
    def nights(self):
        return (self.end - self.start).days

    @property
    def total(self):
        return self.agreed_total if self.status in LIVE + ["Completed"] else 0

    @property
    def paid(self):
        return sum(x.amount for x in self.payment_set.all())

    @property
    def balance(self):
        return self.total - self.paid

    @property
    def payment_status(self):
        if self.balance < 0:
            return "Credit"
        if not self.total:
            return "No balance"
        if not self.balance:
            return "Paid"
        return "Partial" if self.paid else "Unpaid"

    @property
    def cancellable(self):
        return (
            self.status in LIVE[:2]
            and timezone.localdate() <= self.start
            and Lodge.objects.filter(allow_requests=True).exists()
        )


class Payment(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=30)
    reference = models.CharField(max_length=60, unique=True)
    date = models.DateField()
    staff = models.ForeignKey(User, on_delete=models.PROTECT)


class Event(models.Model):
    actor = models.ForeignKey(User, null=True, on_delete=models.PROTECT)
    booking = models.ForeignKey(Booking, null=True, on_delete=models.PROTECT)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=300)
    public = models.BooleanField(default=False)
