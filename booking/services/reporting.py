"""Monthly report aggregation: one grouped ORM query for all floors."""
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce, Extract

from booking.models import Booking, Floor

WORK_HOURS_PER_DAY = 12


def days_in_range(start, end):
    seconds = (end - start).total_seconds()
    return max(1, int(round(seconds / 86400.0)))


def occupancy_percent(minutes, rooms, days):
    denominator = rooms * days * WORK_HOURS_PER_DAY * 60
    if denominator <= 0:
        return 0.0
    return round((float(minutes) / float(denominator)) * 100.0, 1)


def _aggregate_queryset(month_start, month_end):
    window = Q(
        rooms__bookings__status=Booking.Status.ACTIVE,
        rooms__bookings__start_at__gte=month_start,
        rooms__bookings__start_at__lt=month_end,
    )
    minutes = Extract(
        F("rooms__bookings__end_at") - F("rooms__bookings__start_at"), "epoch"
    ) / 60.0
    return (
        Floor.objects.values("id", "code", "name")
        .annotate(
            room_total=Count("rooms", distinct=True),
            booking_total=Count("rooms__bookings", filter=window, distinct=True),
            minute_total=Coalesce(Sum(minutes, filter=window), 0.0),
        )
        .order_by("id")
    )


def _to_row(item, days):
    rooms = int(item["room_total"] or 0)
    bookings = int(item["booking_total"] or 0)
    minutes = int(round(float(item["minute_total"] or 0)))
    return {
        "floor_id": item["id"],
        "floor_code": item["code"],
        "floor_name": item["name"],
        "rooms": rooms,
        "bookings": bookings,
        "minutes": minutes,
        "occupancy": occupancy_percent(minutes, rooms, days),
    }


def build_report(month_start, month_end, days):
    rows = [_to_row(item, days) for item in _aggregate_queryset(month_start, month_end)]
    total_rooms = sum(row["rooms"] for row in rows)
    total_bookings = sum(row["bookings"] for row in rows)
    total_minutes = sum(row["minutes"] for row in rows)
    totals = {
        "rooms": total_rooms,
        "bookings": total_bookings,
        "minutes": total_minutes,
        "occupancy": occupancy_percent(total_minutes, total_rooms, days),
    }
    return rows, totals
