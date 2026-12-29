from app.database import now


def audit(db, event, user_id=None, attempt_id=None, result=None, metadata=None):
    db.audit_events.insert_one(
        {
            "timestamp": now(),
            "userId": user_id,
            "attemptId": attempt_id,
            "eventType": event,
            "result": result,
            "metadata": metadata or {},
        }
    )

    if event in ("ACCOUNT_LOCKED", "STEP_UP_FAILED_SESSION_TERMINATED") or (
        event == "AUTH_FAILURE"
        and (metadata or {}).get("stage")
        in ("face", "voiceLiveness", "gestureLiveness", "challenge")
    ):
        db.security_alerts.insert_one(
            {
                "userId": user_id,
                "attemptId": attempt_id,
                "timestamp": now(),
                "type": event,
                "stage": (metadata or {}).get("stage"),
                "result": result,
            }
        )
