import numpy as np

VERSION = "landmark-dtw-v1"


def features(frames):
    times = np.array([f["t"] for f in frames], dtype=float)
    points = np.array([f["points"] for f in frames], dtype=float)
    if (
        points.shape != (len(frames), 21, 3)
        or not np.isfinite(points).all()
        or np.abs(points).max() > 3
    ):
        raise ValueError("Invalid landmark coordinates")
    if (
        np.any(np.diff(times) <= 0)
        or np.max(np.diff(times)) > 400
        or not 1800 <= times[-1] - times[0] <= 12000
    ):
        raise ValueError("Capture 2–12 seconds with continuous hand tracking")
    centered = points - points[:, :1, :]
    scale = np.linalg.norm(centered[:, 9], axis=1)
    if np.min(scale) < 0.015:
        raise ValueError("Hand too small; move closer to the camera")
    normalized = centered / scale[:, None, None]
    # Wrist-centered, scale-normalized shape preserves orientation and finger motion.
    path = (points[:, 0] - points[0, 0]) / np.median(scale)
    values = np.concatenate([normalized.reshape(len(frames), -1), path * 0.4], axis=1)
    motion = float(
        np.mean(np.linalg.norm(np.diff(normalized, axis=0), axis=2))
        + np.mean(np.linalg.norm(np.diff(path, axis=0), axis=1))
    )
    if motion < 0.001:
        raise ValueError("Perform a dynamic gesture, not a still pose")
    return values, points[:, 0], times, motion


def dtw_distance(a, b):
    """Length-normalized dynamic programming alignment with Euclidean frame cost."""
    a, b = np.asarray(a), np.asarray(b)
    previous = np.full(len(b) + 1, np.inf)
    previous[0] = 0
    for x in a:
        current = np.full(len(b) + 1, np.inf)
        costs = np.sqrt(np.mean((b - x) ** 2, axis=1))
        for j, cost in enumerate(costs, 1):
            current[j] = cost + min(previous[j], current[j - 1], previous[j - 1])
        previous = current
    return float(previous[-1] / (len(a) + len(b)))


def similarity(a, b):
    return float(np.exp(-4 * dtw_distance(a, b)))


def prepare(frames):
    values, _, _, motion = features(frames)
    # Bound quadratic comparison cost while retaining temporal ordering.
    indices = np.linspace(0, len(values) - 1, min(len(values), 90)).astype(int)
    return {
        "sequence": values[indices].tolist(),
        "frames": len(frames),
        "duration": (frames[-1]["t"] - frames[0]["t"]) / 1000,
        "motion": motion,
    }


def motion_error(frames, direction):
    _, wrist, times, _ = features(frames)
    # Frame timestamps already measure time since Capture was pressed, exactly
    # like the UI prompts. Subtracting the first detection shifts the phases.
    if times[0] > 400 or times[-1] < 6500:
        return "Keep your hand visible before capture and throughout all 7 seconds."
    hold = wrist[(times >= 3000) & (times < 5000)]
    if len(hold) < 10:
        return "Hand tracking was lost during the hold. Keep your whole hand visible."
    if np.max(np.linalg.norm(hold - hold.mean(axis=0), axis=1)) > 0.07:
        return "Hold your hand still during the HOLD step. Move only when the direction prompt appears."
    delta = np.median(wrist[times >= 6200], axis=0) - np.median(hold, axis=0)
    axis, sign = {"LEFT": (0, -1), "RIGHT": (0, 1), "UP": (1, -1), "DOWN": (1, 1)}[
        direction
    ]
    shown_direction = {"LEFT": "RIGHT", "RIGHT": "LEFT"}.get(direction, direction)
    if sign * delta[axis] <= 0.12:
        return f"Move {shown_direction} in the mirror preview by at least one eighth of the screen, then stay there until capture ends."
    if abs(delta[1 - axis]) >= abs(delta[axis]) * 0.8:
        return f"Move straight {shown_direction}, rather than diagonally, and keep your hand visible."
    return None


def verify_motion(frames, direction):
    return motion_error(frames, direction) is None


def identity_segment(frames):
    return [f for f in frames if f["t"] < 3000]
