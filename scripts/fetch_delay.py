#!/usr/bin/env python3
"""Fetch train operation info for Osaka Loop Line / JR Kyoto Line
from Yahoo! Transit (which republishes railway operators' announcements)
and write delay.json for the commute page.

Stdlib only. On any fetch/parse failure, writes status "unknown"
so the page can fall back to the official-links display.
"""
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://transit.yahoo.co.jp/diainfo/area/6"
JST = timezone(timedelta(hours=9))

TARGETS = {
    "kanjo": "大阪環状線",
    "kyoto": "JR京都線",
}


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode("utf-8", errors="replace")


def fetch_full_detail(code: str, fallback: str) -> str:
    """Get the untruncated detail from the line's own info page."""
    try:
        page = fetch(f"https://transit.yahoo.co.jp/diainfo/{code}/0")
        m = re.search(r'property="og:description" content="([^"]+)"', page)
        if m:
            text = html.unescape(m.group(1))
            text = re.sub(r"（[^）]*時点の情報です[^）]*）\s*$", "", text)
            return text.strip()[:200]
    except Exception:
        pass
    return fallback


def fetch_trouble_rows() -> dict:
    """Return {line_name: detail_text} for lines with active info."""
    page = fetch(URL)
    if "mdAreaMajorLine" not in page:
        raise ValueError("unexpected page structure")
    rows = {}
    sec = re.search(
        r'mdStatusTroubleLine(.*?)(?:mdAreaMajorLine|</body>)', page, re.S
    )
    if sec:
        for m in re.finditer(
            r'<a href="/diainfo/(\d+)/0">([^<]+)</a></td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>',
            sec.group(1),
            re.S,
        ):
            code, name = m.group(1), clean(m.group(2))
            detail = clean(m.group(4))
            if name in TARGETS.values():
                detail = fetch_full_detail(code, detail)
            rows[name] = detail[:200]
    return rows


def main() -> int:
    now = datetime.now(JST).isoformat(timespec="seconds")
    lines = {}
    try:
        trouble = fetch_trouble_rows()
        for key, name in TARGETS.items():
            if name in trouble:
                lines[key] = {
                    "name": name,
                    "status": "delay",
                    "detail": trouble[name],
                }
            else:
                lines[key] = {"name": name, "status": "normal", "detail": ""}
    except Exception as exc:
        print(f"fetch failed: {exc}", file=sys.stderr)
        for key, name in TARGETS.items():
            lines[key] = {"name": name, "status": "unknown", "detail": ""}
    data = {
        "updated_at": now,
        "source": "Yahoo!路線情報 運行情報",
        "lines": lines,
    }
    with open("delay.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
