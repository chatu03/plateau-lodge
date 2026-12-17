def room_data(room):
    return dict(
        id=room.id,
        number=room.number,
        name=room.name,
        kind=room.kind,
        capacity=room.capacity,
        rate=room.rate,
        active=room.active,
        description=room.description,
        amenities=room.amenities,
        cover=room.cover,
    )


def booking_data(b):
    return dict(
        ref=b.ref,
        room=b.room_id,
        start=b.start,
        end=b.end,
        guests=b.guests,
        status=b.status,
        rate=b.rate,
        agreed_total=b.agreed_total,
        paid=b.paid,
        balance=b.balance,
        payment_status=b.payment_status,
        expires=b.expires if b.status == "Pending" else None,
        cancellation_requested=b.requested,
    )
