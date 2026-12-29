"""Models for roombook.

The booking status is a real ``TextChoices`` enum.  Overlap safety is backed
by a partial unique index on (room, start_at) for active bookings plus the room
row lock taken in ``services.booking.create_booking``.
"""
from django.db import models


class Floor(models.Model):
    code = models.CharField(max_length=8, unique=True)
    name = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return "%s %s" % (self.code, self.name)


class Room(models.Model):
    code = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=40)
    floor = models.ForeignKey(Floor, on_delete=models.PROTECT, related_name="rooms")
    capacity = models.PositiveSmallIntegerField()
    equipment = models.CharField(max_length=120)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return "%s %s" % (self.code, self.name)


class Employee(models.Model):
    employee_no = models.CharField(max_length=12, unique=True)
    name = models.CharField(max_length=40)
    department = models.CharField(max_length=40)
    email = models.EmailField(max_length=120)

    class Meta:
        ordering = ["employee_no"]

    def __str__(self):
        return "%s %s" % (self.employee_no, self.name)


class Booking(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "进行中"
        DONE = "done", "已完成"
        CANCELED = "canceled", "已取消"

    title = models.CharField(max_length=120)
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="bookings")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="bookings")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_at", "id"]
        constraints = [
            models.UniqueConstraint(
                condition=models.Q(("status", "active")),
                fields=("room", "start_at"),
                name="uniq_active_room_start",
            ),
        ]
        indexes = [
            models.Index(fields=["room", "start_at"], name="booking_room_start_idx"),
            models.Index(fields=["status"], name="booking_status_idx"),
            models.Index(fields=["start_at"], name="booking_start_idx"),
        ]

    def __str__(self):
        return "%s %s" % (self.title, self.start_at)
