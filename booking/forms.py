"""Input parsing and validation for the roombook write endpoints."""
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from booking.models import Employee, Room

LOCAL_ZONE = ZoneInfo("Asia/Shanghai")
MIN_DURATION_MINUTES = 30
MAX_DURATION_MINUTES = 240


@dataclass
class BookingInput:
    title: str
    room: Room
    employee: Employee
    start_at: datetime
    end_at: datetime


@dataclass
class InputError:
    code: str
    message: str
    status: int = 422


def positive_int(raw):
    if raw is None:
        return None
    text = str(raw).strip()
    if not text.isdigit():
        return None
    value = int(text)
    return value if value > 0 else None


def parse_local_datetime(value):
    if value is None:
        return None
    text = str(value).strip().replace(" ", "T")
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=LOCAL_ZONE)
    return parsed.astimezone(LOCAL_ZONE)


def format_local_iso(value):
    if value is None:
        return ""
    if value.tzinfo is None:
        return value.replace(tzinfo=LOCAL_ZONE).isoformat()
    return value.astimezone(LOCAL_ZONE).isoformat()


def parse_month_range(raw):
    text = (raw or "").strip()
    if not text:
        today = datetime.now(LOCAL_ZONE).date()
        text = "%04d-%02d" % (today.year, today.month)
    parts = text.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        return None
    if not parts[0].isdigit() or not parts[1].isdigit():
        return None
    year, month = int(parts[0]), int(parts[1])
    if year < 1 or year > 9999 or month < 1 or month > 12:
        return None
    if year == 9999 and month == 12:
        return None
    start = datetime(year, month, 1, tzinfo=LOCAL_ZONE)
    if month == 12:
        end = datetime(year + 1, 1, 1, tzinfo=LOCAL_ZONE)
    else:
        end = datetime(year, month + 1, 1, tzinfo=LOCAL_ZONE)
    return "%04d-%02d" % (year, month), start, end


def _parse_window(post):
    start_at = parse_local_datetime(post.get("start_at"))
    end_at = parse_local_datetime(post.get("end_at"))
    if start_at is None or end_at is None:
        return None, None, InputError("time_invalid", "开始或结束时间格式不合法")
    if end_at <= start_at:
        return None, None, InputError("time_order", "结束时间必须晚于开始时间")
    minutes = int((end_at - start_at).total_seconds() // 60)
    if minutes < MIN_DURATION_MINUTES:
        return None, None, InputError("duration_short", "预约时长不能少于 30 分钟")
    if minutes > MAX_DURATION_MINUTES:
        return None, None, InputError("duration_long", "预约时长不能超过 240 分钟")
    return start_at, end_at, None


def parse_booking_form(post):
    title = (post.get("title") or "").strip()
    if not title:
        return None, InputError("title_required", "预约标题不能为空")
    if len(title) > 120:
        return None, InputError("title_too_long", "预约标题不能超过 120 个字符")
    room_id = positive_int(post.get("room"))
    if room_id is None:
        return None, InputError("room_invalid", "会议室参数不合法")
    employee_id = positive_int(post.get("employee"))
    if employee_id is None:
        return None, InputError("employee_invalid", "预约人参数不合法")
    start_at, end_at, error = _parse_window(post)
    if error is not None:
        return None, error
    room = Room.objects.filter(pk=room_id).first()
    if room is None:
        return None, InputError("room_not_found", "会议室不存在")
    employee = Employee.objects.filter(pk=employee_id).first()
    if employee is None:
        return None, InputError("employee_not_found", "预约人不存在")
    return BookingInput(title, room, employee, start_at, end_at), None
