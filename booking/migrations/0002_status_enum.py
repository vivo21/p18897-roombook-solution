# Alternative implementation: exclusion constraint instead of a unique index.
from django.db import migrations, models


def forward_status(apps, schema_editor):
    Booking = apps.get_model("booking", "Booking")
    Booking.objects.filter(status="legacy_done").update(status="done")


def backward_status(apps, schema_editor):
    Booking = apps.get_model("booking", "Booking")
    Booking.objects.filter(status="done").update(status="legacy_done")


EXCLUSION_SQL = (
    "ALTER TABLE booking_booking ADD CONSTRAINT no_overlap_active_room "
    "EXCLUDE USING gist (room_id WITH =, "
    "tstzrange(start_at, end_at, '[)') WITH &&) "
    "WHERE (status = 'active')"
)
DROP_EXCLUSION_SQL = (
    "ALTER TABLE booking_booking DROP CONSTRAINT IF EXISTS no_overlap_active_room"
)


class Migration(migrations.Migration):

    dependencies = [
        ("booking", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="booking",
            name="status",
            field=models.CharField(
                choices=[("active", "进行中"), ("done", "已完成"), ("canceled", "已取消")],
                default="active",
                max_length=16,
            ),
        ),
        migrations.RunSQL(
            sql="CREATE EXTENSION IF NOT EXISTS btree_gist",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.RunPython(forward_status, backward_status),
        migrations.RunSQL(sql=EXCLUSION_SQL, reverse_sql=DROP_EXCLUSION_SQL),
    ]
