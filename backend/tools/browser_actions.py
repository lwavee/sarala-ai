"""Resolve and execute public browser requests with validation and verification."""

import os
import re
from time import perf_counter, time
from urllib.parse import urlencode, urlparse
import webbrowser
import requests


SITES = {
    "youtube": ("YouTube", "https://www.youtube.com/", "results", "search_query"),
    "google": ("Google", "https://www.google.com/", "search", "q"),
    "github": ("GitHub", "https://github.com/", "search", "q"),
    "wikipedia": ("Wikipedia", "https://en.wikipedia.org/", "w/index.php", "search"),
}
SITE_NAMES = r"youtube|यूट्यूब|google|गूगल|github|गिटहब|wikipedia|विकिपीडिया"
SITE = rf"(?P<site>{SITE_NAMES})"
OPEN = r"(?:open|launch|visit|go\s+to|खोलो|खोलें|खोलिए|kholo|khol|chalo|chalao)"
SEARCH = r"(?:search(?:\s+for)?|find|play|look\s+up|dhundo|ढूँढो|ढूंढो|खोजो|खोजें|सर्च(?:\s+करो)?|chalao)"
SEARCH_PATTERNS = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    rf"(?:{OPEN})\s+{SITE}\s+(?:and|then|and\s+then|aur|और)\s+{SEARCH}\s+(?P<query>.+)",
    rf"{SEARCH}\s+(?P<query>.+?)\s+(?:on|in|par|pe|पर|पे)\s+{SITE}",
    rf"{SITE}\s+(?:par|pe|पर|पे)\s+(?P<query>.+?)\s+(?:search|सर्च|खोज|ढूँढ|ढूंढ|chalao|चलाओ)\s*(?:karo|करो|करें|करिए)?",
    rf"{SITE}\s+(?:par|pe|पर|पे)\s+{SEARCH}\s+(?P<query>.+)",
    rf"{SITE}\s+(?:par|pe|पर|पे)\s+(?P<query>.+?)\s+(?:dhundo|ढूँढो|ढूंढो|खोजो|खोजें)",
))
OPEN_PATTERN = re.compile(rf"(?:{OPEN}\s+{SITE}|(?P<site_after>{SITE_NAMES})\s+{OPEN})", re.IGNORECASE)
URL_PATTERN = re.compile(
    rf"(?:{OPEN}\s+(?P<url>(?:https?://)?[a-z0-9.-]+\.[a-z]{{2,}}(?:/[^\s]*)?)|(?P<url_after>(?:https?://)?[a-z0-9.-]+\.[a-z]{{2,}}(?:/[^\s]*)?)\s+{OPEN})",
    re.IGNORECASE,
)

SITE_ALIASES = {
    "यूट्यूब": "youtube",
    "गूगल": "google",
    "गिटहब": "github",
    "विकिपीडिया": "wikipedia",
}


def browser_action(message: str) -> dict | None:
    text = re.sub(r"^\s*(?:sarala|sarla|सरला)[,\s]+", "", message, flags=re.IGNORECASE)
    text = " ".join(text.strip().split()).rstrip(".!?।")
    for pattern in SEARCH_PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            query = match["query"].strip()
            if len(query) > 300 or any(ord(char) < 32 for char in query):
                raise ValueError("Enter a search query of at most 300 characters.")
            return _action(match["site"], query)
    match = OPEN_PATTERN.fullmatch(text)
    if match:
        return _action(match["site"] or match["site_after"])
    url_match = URL_PATTERN.fullmatch(text)
    if url_match:
        raw_url = (url_match["url"] or url_match["url_after"]).strip()
        return _custom_url_action(raw_url)
    return None


def _action(site: str, query: str = "") -> dict:
    site = SITE_ALIASES.get(site, site.lower())
    name, base, path, parameter = SITES[site]
    return {
        "kind": "browser_navigation",
        "name": f"Search {name}" if query else f"Open {name}",
        "url": f"{base}{path}?{urlencode({parameter: query})}" if query else base,
        "query": query,
        "status": "awaiting_permission",
        "created_at": int(time() * 1000),
    }


def _custom_url_action(raw_url: str) -> dict:
    normalized = raw_url if raw_url.startswith(("https://", "http://")) else f"https://{raw_url}"
    parsed = urlparse(normalized)
    if parsed.scheme != "https" or not parsed.netloc or parsed.hostname in ("localhost", "127.0.0.1", "0.0.0.0"):
        raise ValueError("Only public HTTPS websites are allowed.")
    return {
        "kind": "browser_navigation",
        "name": f"Open {parsed.netloc}",
        "url": normalized,
        "query": "",
        "status": "awaiting_permission",
        "created_at": int(time() * 1000),
    }


def execute_browser_action(url: str, query: str = "", name: str = "") -> dict:
    """Validate, open in the system browser, and verify the destination."""
    start = perf_counter()
    steps = [
        {"label": "Validating destination URL", "status": "completed"},
    ]
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.hostname in ("localhost", "127.0.0.1", "0.0.0.0"):
        return {
            "status": "failed",
            "error": "Only public HTTPS URLs are permitted.",
            "steps": [{"label": "Validating destination URL", "status": "failed"}],
            "duration_ms": round((perf_counter() - start) * 1000),
        }

    opened = False
    try:
        if os.name == "nt":
            os.startfile(url)
            opened = True
        else:
            opened = webbrowser.open(url, new=2)
    except Exception as exc:
        steps.append({"label": "Opening browser", "status": "failed"})
        return {
            "status": "failed",
            "error": f"Failed to open browser: {exc}",
            "steps": steps,
            "duration_ms": round((perf_counter() - start) * 1000),
        }

    steps.append({"label": "Opening browser", "status": "completed" if opened else "failed"})

    http_status = None
    verify_error = None
    try:
        resp = requests.head(url, allow_redirects=True, timeout=6, headers={"User-Agent": "SaralaAI/1.0"})
        http_status = resp.status_code
        steps.append({"label": f"Verifying destination (HTTP {http_status})", "status": "completed"})
    except Exception as exc:
        verify_error = str(exc)
        steps.append({"label": "Verifying destination", "status": "warning"})

    duration_ms = round((perf_counter() - start) * 1000)
    if not opened:
        return {
            "status": "failed",
            "error": "The operating system did not open the browser.",
            "steps": steps,
            "duration_ms": duration_ms,
        }

    msg = f"Opened {name or parsed.netloc} in your browser"
    if query:
        msg += f" and searched for '{query}'"
    if http_status:
        msg += f" (verified HTTP {http_status})."
    elif verify_error:
        msg += " (browser opened; network verification timed out)."
    else:
        msg += "."

    return {
        "status": "completed",
        "message": msg,
        "url": url,
        "http_status": http_status,
        "steps": steps,
        "duration_ms": duration_ms,
    }
