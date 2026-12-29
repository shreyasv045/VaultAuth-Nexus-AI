from datetime import datetime, timezone
from pymongo import MongoClient


def now():
    return datetime.now(timezone.utc)


def connect(settings):
    client = MongoClient(
        settings.mongodb_uri, serverSelectionTimeoutMS=2500, tz_aware=True
    )
    return client, client[settings.mongodb_database]


def initialize(db):
    db.command("ping")
    db.users.create_index("username", unique=True)
    db.biometric_profiles.create_index("userId", unique=True)
    for name in (
        "challenges",
        "enrollments",
        "sessions",
        "rate_limits",
        "audio_fingerprints",
    ):
        db[name].create_index("expiresAt", expireAfterSeconds=0)
    db.auth_attempts.create_index([("userId", 1), ("createdAt", -1)])
    db.audit_events.create_index([("userId", 1), ("timestamp", -1)])

    db.behavior_profiles.create_index("userId", unique=True)
    for name in ("continuous_auth_events", "security_alerts"):
        db[name].create_index([("userId", 1), ("timestamp", -1)])
        db[name].create_index("timestamp", expireAfterSeconds=30 * 86400)

    db.model_metadata.create_index("name", unique=True)
    db.experiments.create_index("runId", unique=True)
