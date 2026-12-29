"""Coarse user-agent families only. Not an identity proof or fingerprint."""


def metadata(user_agent):
    ua = user_agent.lower()
    browser = next(
        (
            label
            for key, label in [
                ("edg/", "Edge"),
                ("firefox/", "Firefox"),
                ("chrome/", "Chrome"),
                ("safari/", "Safari"),
            ]
            if key in ua
        ),
        "Other",
    )
    os = next(
        (
            label
            for key, label in [
                ("android", "Android"),
                ("iphone", "iOS"),
                ("windows", "Windows"),
                ("macintosh", "macOS"),
                ("linux", "Linux"),
            ]
            if key in ua
        ),
        "Other",
    )
    return {"browserFamily": browser, "osFamily": os}
