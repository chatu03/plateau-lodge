"""Run once, on an empty development database only."""

import secrets
import json
from django.contrib.auth.models import Group
from desk.models import Room, Lodge, User
from django.conf import settings
from django.db import transaction
from pathlib import Path

with transaction.atomic():
    if Room.objects.exists() or User.objects.exists() or Lodge.objects.exists():
        raise RuntimeError("Use an empty preview database.")
    source = Path("js/rooms-data.js").read_text()
    import re

    rooms = json.loads(
        re.sub(
            r"(\w+): ",
            r'"\1": ',
            re.sub("//.*", "", source[source.index("[") : source.rindex("]") + 1]),
        )
    )
    for item in rooms:
        Room.objects.create(
            number=str(100 + item["id"]),
            kind=item["name"].split()[-1],
            name=item["name"],
            sample="/" + item["image"],
            rate=item["price"],
            capacity=item["capacity"],
            amenities=", ".join(item["amenities"]),
            description=item["description"],
        )
    Lodge.objects.create(
        address="New Mayadi Area, Off Ukwimi Road, Petauke, Zambia",
        email="petaukeplateau@gmail.com",
        phone="+260 76 3556222",
        directions="https://www.google.com/maps/dir/?api=1&destination=New+Mayadi+Area+Off+Ukwimi+Road+Petauke+Zambia",
        policy="Preview only. Reception reviews each reservation request.",
        cancellation="Preview policy · You may request cancellation before check-in, up to the arrival date. Reception must approve.",
        allow_requests=True,
    )
    lines = ["Petauke Plateau — temporary preview accounts only"]
    for role in ("guest", "reception", "admin"):
        email = role + "@example.test"
        password = secrets.token_urlsafe(14)
        create = (
            User.objects.create_superuser
            if role == "admin"
            else User.objects.create_user
        )
        u = create(email, email, password)
        if role == "reception":
            u.groups.add(Group.objects.create(name="Reception"))
        lines.append(f"{role}   {email}   {password}")
    (settings.PRIVATE / "accounts.txt").write_text("\n".join(lines))
