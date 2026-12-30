"""Business layer for roombook (views contain no ORM and no SQL)."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from booking import forms
from booking.models import Booking, Floor, Room
from booking.services import notify, reporting

PAGE_SIZE = 10
STATUS_LABELS = {
    "active": "进行中",
    "done": "已完成",
    "canceled": "已取消",
}


def parse_positive_int(raw):
    return forms.positive_int(raw)


def _status_label(value):
    return STATUS_LABELS.get(value, value)


def _format_local(value):
    return timezone.localtime(value, forms.LOCAL_ZONE).strftime("%Y-%m-%d %H:%M")


def _serialize_booking(booking):
    return {
        "id": booking.id,
        "title": booking.title,
        "room_id": booking.room_id,
        "room_code": booking.room.code,
        "room_name": booking.room.name,
        "floor_name": booking.room.floor.name,
        "employee_id": booking.employee_id,
        "employee_no": booking.employee.employee_no,
        "employee_name": booking.employee.name,
        "employee_email": booking.employee.email,
        "start_at": booking.start_at,
        "end_at": booking.end_at,
        "start_display": _format_local(booking.start_at),
        "end_display": _format_local(booking.end_at),
        "status": booking.status,
        "status_label": _status_label(booking.status),
    }


def _booking_queryset():
    return Booking.objects.select_related("room__floor", "employee")


def list_rooms(floor_id=None):
    queryset = Room.objects.select_related("floor").order_by("floor_id", "code")
    if floor_id is not None:
        queryset = queryset.filter(floor_id=floor_id)
    return [
        {
            "id": room.id,
            "code": room.code,
            "name": room.name,
            "floor_id": room.floor_id,
            "floor_code": room.floor.code,
            "floor_name": room.floor.name,
            "capacity": room.capacity,
            "equipment": room.equipment,
        }
        for room in queryset
    ]


def list_bookings(params):
    queryset = _booking_queryset()
    room_id = forms.positive_int(params.get("room"))
    if room_id is not None:
        queryset = queryset.filter(room_id=room_id)
    status = (params.get("status") or "").strip()
    if status:
        queryset = queryset.filter(status=status)
    total = queryset.count()
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = forms.positive_int(params.get("page")) or 1
    if page > pages:
        page = pages
    offset = (page - 1) * PAGE_SIZE
    rows = queryset.order_by("start_at", "id")[offset:offset + PAGE_SIZE]
    return {
        "bookings": [_serialize_booking(item) for item in rows],
        "total": total,
        "page": page,
        "pages": pages,
        "prev_page": page - 1 if page > 1 else None,
        "next_page": page + 1 if page < pages else None,
    }


def get_booking(booking_id):
    booking = _booking_queryset().filter(pk=booking_id).first()
    return None if booking is None else _serialize_booking(booking)


def _first_conflict(room_id, start_at, end_at):
    active = Booking.Status.ACTIVE
    queryset = Booking.objects.filter(
        room_id=room_id,
        status=active,
        start_at__lt=end_at,
        end_at__gt=start_at,
    ).order_by("id")
    return queryset.values_list("id", flat=True).first()


def create_booking(payload):
    """Serialize writers per room, then let the exclusion constraint arbitrate.

    Locking the room row in the insert transaction establishes a deterministic
    lock order for concurrent requests to the same room.  The exclusion
    constraint still decides overlap: one INSERT commits and each loser raises
    IntegrityError, which is the only database error translated to HTTP 409.
    Other database errors are deliberately not swallowed here.
    """
    try:
        with transaction.atomic():
            Room.objects.select_for_update().get(pk=payload.room.pk)
            booking = Booking.objects.create(
                title=payload.title,
                room=payload.room,
                employee=payload.employee,
                start_at=payload.start_at,
                end_at=payload.end_at,
                status=Booking.Status.ACTIVE,
            )
            return booking, 201
    except IntegrityError:
        return None, 409


def cancel_booking(booking_id):
    with transaction.atomic():
        booking = (
            Booking.objects.select_for_update()
            .select_related("employee")
            .filter(pk=booking_id)
            .first()
        )
        if booking is None:
            return "missing"
        if booking.status != Booking.Status.ACTIVE:
            return "conflict"
        booking.status = Booking.Status.CANCELED
        booking.save(update_fields=["status"])
        notify.cancel_notice(
            {"title": booking.title, "employee_email": booking.employee.email}
        )
    return "ok"


def monthly_report(month_raw):
    parsed = forms.parse_month_range(month_raw)
    if parsed is None:
        return None
    month_label, month_start, month_end = parsed
    days = reporting.days_in_range(month_start, month_end)
    rows, totals = reporting.build_report(month_start, month_end, days)
    return {"month": month_label, "rows": rows, "totals": totals}


def check_availability(params):
    room_id = forms.positive_int(params.get("room_id"))
    start_at = forms.parse_local_datetime(params.get("start"))
    end_at = forms.parse_local_datetime(params.get("end"))
    if room_id is None or start_at is None or end_at is None:
        return {"error": "room_id、start 与 end 均为必填项"}, 422
    if end_at <= start_at:
        return {"error": "结束时间必须晚于开始时间"}, 422
    conflict_id = _first_conflict(room_id, start_at, end_at)
    return {
        "room_id": room_id,
        "available": conflict_id is None,
        "conflict_booking_id": conflict_id,
        "start_at": forms.format_local_iso(start_at),
        "end_at": forms.format_local_iso(end_at),
    }, 200
