"""Thin HTTP layer for roombook.

Every view parses the request, delegates to ``booking.services.booking`` and
renders the unchanged templates.  No ORM query and no SQL string lives here.
"""
from django.http import Http404, HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render

from booking.forms import parse_booking_form
from booking.services import booking as booking_service


def _html_error(message, status):
    body = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        "<title>请求失败</title></head><body>"
        '<p data-error="%s">%s</p></body></html>' % (status, message)
    )
    return HttpResponse(body, status=status, content_type="text/html; charset=utf-8")


def home_view(request):
    return redirect("/rooms")


def rooms_view(request):
    floor_id = booking_service.parse_positive_int(request.GET.get("floor"))
    rooms = booking_service.list_rooms(floor_id)
    return render(request, "booking/rooms.html", {"rooms": rooms})


def bookings_view(request):
    context = booking_service.list_bookings(request.GET)
    return render(request, "booking/bookings.html", context)


def booking_detail_view(request, booking_id):
    booking = booking_service.get_booking(booking_id)
    if booking is None:
        raise Http404("预约不存在")
    return render(request, "booking/booking_detail.html", {"b": booking})


def booking_create_view(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    payload, error = parse_booking_form(request.POST)
    if error is not None:
        return _html_error(error.message, error.status)
    booking, status = booking_service.create_booking(payload)
    if status != 201:
        return _html_error("该会议室在所选时段已有预约", 409)
    return redirect("/bookings/%s" % booking.id)


def booking_cancel_view(request, booking_id):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    outcome = booking_service.cancel_booking(booking_id)
    if outcome == "missing":
        raise Http404("预约不存在")
    if outcome == "conflict":
        return _html_error("只有进行中的预约可以取消", 409)
    return redirect("/bookings/%s" % booking_id)


def reports_view(request):
    report = booking_service.monthly_report(request.GET.get("month"))
    if report is None:
        return _html_error("月份格式应为 YYYY-MM", 422)
    return render(request, "booking/reports.html", report)


def availability_api(request):
    payload, status = booking_service.check_availability(request.GET)
    return JsonResponse(payload, status=status)
