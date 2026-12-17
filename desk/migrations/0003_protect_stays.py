from django.db import migrations, models
from django.utils import timezone
from django.conf import settings
from datetime import timedelta


def backfill(apps, schema_editor):
    deadline = timezone.now() + timedelta(minutes=settings.HOLD_MINUTES)
    for b in apps.get_model("desk", "Booking").objects.iterator():
        b.agreed_total = b.rate * (b.end - b.start).days
        if b.status == "Pending":
            b.expires = deadline
        b.save(update_fields=["expires", "agreed_total"])


def guard(operation):
    # Django's SQLite schema editor rebuilds tables. Reinstall these guards
    # following any future migration that rebuilds desk_booking.
    name = "stay_guard_" + operation.lower()
    live = "('Pending','Confirmed','In house')"
    return migrations.RunSQL(
        f"""
    CREATE TRIGGER {name} BEFORE {operation} ON desk_booking
    WHEN NEW.status IN {live} AND EXISTS (
      SELECT 1 FROM desk_booking prior WHERE prior.room_id=NEW.room_id
        AND prior.id != NEW.id AND prior.status IN {live}
        AND prior.start < NEW.end AND prior.end > NEW.start
    )
    BEGIN SELECT RAISE(ABORT, 'overlapping stay'); END;
    """,
        f"DROP TRIGGER IF EXISTS {name}",
    )


class Migration(migrations.Migration):
    dependencies = [("desk", "0002_holds")]
    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
        migrations.AlterField(
            "booking",
            "agreed_total",
            models.DecimalField(max_digits=16, decimal_places=2),
        ),
        migrations.AddConstraint(
            "booking",
            models.CheckConstraint(
                condition=~models.Q(status="Pending") | models.Q(expires__isnull=False),
                name="pending_has_deadline",
            ),
        ),
        guard("INSERT"),
        guard("UPDATE"),
    ]
