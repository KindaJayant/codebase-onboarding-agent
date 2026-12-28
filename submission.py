import re


def approved_url(payload):
    if not isinstance(payload, dict) or payload.get("allow_remote") is not True:
        return None
    url = payload.get("repo_url")
    if isinstance(url, str) and re.fullmatch(
        r"https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_][A-Za-z0-9_.-]*/?", url
    ):
        return url.rstrip("/")
    return None
