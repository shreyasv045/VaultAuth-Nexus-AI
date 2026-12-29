"""Research policy names; no NIST or other formal AAL compliance claimed."""

POLICIES = {
    "AAL-LOW": [{"voice", "phrase", "voiceLiveness"}, {"face", "faceLiveness"}],
    "AAL-MEDIUM": [{"voice", "phrase", "voiceLiveness", "face", "faceLiveness"}],
    "AAL-HIGH": [
        {
            "voice",
            "phrase",
            "voiceLiveness",
            "face",
            "faceLiveness",
            "gesture",
            "gestureLiveness",
        }
    ],
}


def select(level, available):
    if level not in POLICIES:
        raise ValueError("Unknown research assurance level")
    for required in POLICIES[level]:
        if required <= set(available):
            return sorted(required)
    raise ValueError(
        "No available modality path satisfies the configured assurance policy"
    )
