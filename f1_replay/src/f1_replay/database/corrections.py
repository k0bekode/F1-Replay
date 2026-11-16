"""Session-scoped cosmetic overrides; imported records stay unchanged."""

from dataclasses import replace
import re


# 
# - cli.py ("from f1_replay.database.corrections import set_correction")
# - replay_repository.py ("from f1_replay.database.corrections import apply_corrections")


SESSION_FIELDS = {"circuit_name", "country_name"}
DRIVER_FIELDS = {"driver_name", "team_name", "team_colour"}


def set_correction(connection, session_id, driver_code, field_name, value, reason, *, enabled=True):
    if field_name not in SESSION_FIELDS | DRIVER_FIELDS:
        raise ValueError("Only cosmetic corrections are supported")
    if (field_name in SESSION_FIELDS) != (driver_code == ""):
        raise ValueError("Driver corrections need a driver code; circuit corrections must not have one")
    if not value.strip() or len(value) > 160 or not reason.strip():
        raise ValueError("A value (1-160 characters) and source/reason are required")
    if field_name == "team_colour" and not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        raise ValueError("Team colour must be six hexadecimal digits, without #")
    with connection.cursor() as cursor:
        cursor.execute("SELECT replay_session_id FROM f1_replay.replay_session WHERE replay_session_id=%s FOR UPDATE", (session_id,))
        if cursor.fetchone() is None:
            raise ValueError("Unknown saved session")
        if driver_code:
            cursor.execute("SELECT 1 FROM f1_replay.session_entry se JOIN f1_replay.driver d USING(driver_id) WHERE se.replay_session_id=%s AND COALESCE(se.driver_code_snapshot,d.driver_code)=%s", (session_id,driver_code))
            if cursor.fetchone() is None:
                raise ValueError("Driver does not belong to this saved session")
        cursor.execute(
            "INSERT INTO f1_replay.manual_correction (replay_session_id,driver_code,field_name,field_value,source_reason,enabled) "
            "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (replay_session_id,driver_code,field_name) DO UPDATE SET "
            "field_value=EXCLUDED.field_value,source_reason=EXCLUDED.source_reason,enabled=EXCLUDED.enabled,"
            "revision=manual_correction.revision+1,updated_at=CURRENT_TIMESTAMP",
            (session_id,driver_code,field_name,value,reason,enabled),
        )


def apply_corrections(session, rows):
    drivers = list(session.drivers)
    changes = {}
    for row in rows:
        field = row["field_name"]
        if not row["enabled"]:
            continue
        if field in SESSION_FIELDS:
            changes[field] = row["field_value"]
        elif field in DRIVER_FIELDS:
            drivers = [replace(driver, **{field: row["field_value"]})
                       if driver.driver_code == row["driver_code"] else driver for driver in drivers]
    return replace(session, drivers=tuple(drivers), overlay_revision=sum(r["revision"] for r in rows), **changes)
