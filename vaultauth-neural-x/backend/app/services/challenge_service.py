import secrets
from datetime import timedelta
from fastapi import HTTPException
from pymongo import ReturnDocument
from app.database import now

WORDS = (
    "silver",
    "amber",
    "ocean",
    "maple",
    "coral",
    "velvet",
    "lunar",
    "crystal",
    "meadow",
    "cobalt",
    "cedar",
    "golden",
)
NOUNS = (
    "falcon",
    "river",
    "forest",
    "island",
    "beacon",
    "tiger",
    "harbor",
    "mountain",
    "garden",
    "planet",
    "willow",
    "compass",
)


def issue(db, owner, kind, seconds):
    record = {
        "_id": secrets.token_urlsafe(24),
        "owner": owner,
        "kind": kind,
        "nonce": secrets.token_urlsafe(24),
        "expiresAt": now() + timedelta(seconds=seconds),
        "used": False,
        "issuedAt": now(),
    }
    if kind == "voice":
        # Six spoken digits provide more entropy; numbers spoken individually improve ASR.
        record["phrase"] = (
            f"{secrets.choice(WORDS)} {secrets.choice(NOUNS)} "
            + " ".join(str(secrets.randbelow(10)) for _ in range(6))
        )
    elif kind == "face":
        record["action"] = secrets.choice(["TURN_LEFT", "TURN_RIGHT", "MOVE_CLOSER"])
    else:
        record["direction"] = secrets.choice(["LEFT", "RIGHT", "UP", "DOWN"])
    db.challenges.insert_one(record)
    return public(record)


def public(record):
    return {
        **{
            k: v
            for k, v in record.items()
            if k
            in (
                "nonce",
                "phrase",
                "direction",
                "expiresAt",
                "kind",
                "action",
                "issuedAt",
            )
        },
        "challengeId": record["_id"],
    }


def consume(db, owner, kind, challenge_id, nonce):
    # Invalid nonce also burns the referenced challenge for this owner.
    record = db.challenges.find_one_and_update(
        {"_id": challenge_id, "owner": owner, "kind": kind, "used": False},
        {"$set": {"used": True}},
        return_document=ReturnDocument.BEFORE,
    )
    if (
        not record
        or record["expiresAt"] <= now()
        or not secrets.compare_digest(record["nonce"], nonce)
    ):
        raise HTTPException(400, "Challenge invalid or expired. Start again.")
    return record
