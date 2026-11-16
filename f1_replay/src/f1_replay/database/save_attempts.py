"""Durable attempts survive a worker crash or an uncertain COMMIT response."""

from uuid import uuid4
from f1_replay.database.connection import database_transaction


# 
# - database_first_replay_loader.py ("from f1_replay.database.save_attempts import begin_attempt, mark_saved")


def begin_attempt(config, connection, plan):
    scheduled=plan.sessions[0]
    with connection.cursor() as cursor:
        cursor.execute("SELECT pid,backend_start FROM pg_stat_activity WHERE pid=pg_backend_pid()")
        backend=cursor.fetchone()
    token=uuid4()
    with database_transaction(config,statement_timeout_ms=5000) as audit:
        with audit.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s,%s)",(plan.season,plan.round_number))
            # Matching backend_start prevents PID reuse being mistaken for an active save.
            cursor.execute(
                "UPDATE f1_replay.save_attempt a SET status='interrupted',finished_at=CURRENT_TIMESTAMP "
                "WHERE a.status='running' AND a.season=%s AND a.round_number=%s AND a.session_type=%s "
                "AND NOT EXISTS (SELECT 1 FROM pg_stat_activity p WHERE p.pid=a.backend_pid AND p.backend_start=a.backend_start)",
                (plan.season,plan.round_number,scheduled.session_type.value))
            cursor.execute(
                "INSERT INTO f1_replay.save_attempt (save_token,season,round_number,session_type,backend_pid,backend_start) VALUES (%s,%s,%s,%s,%s,%s)",
                (token,plan.season,plan.round_number,scheduled.session_type.value,backend["pid"],backend["backend_start"]))
    return token


def mark_saved(connection,token):
    # This change commits atomically with the session payload, never afterwards.
    with connection.cursor() as cursor:
        cursor.execute("UPDATE f1_replay.save_attempt SET status='saved',finished_at=CURRENT_TIMESTAMP WHERE save_token=%s",(token,))
