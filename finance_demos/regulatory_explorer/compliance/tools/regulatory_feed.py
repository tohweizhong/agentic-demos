# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Clean-room public FINRA HTML parser tools for regulatory feed lookups."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

FINRA_BASE_URL = "https://www.finra.org"
FINRA_NOTICES_URL = f"{FINRA_BASE_URL}/rules-guidance/notices"
FINRA_RULEBOOK_BASE_URL = f"{FINRA_BASE_URL}/rules-guidance/rulebooks/finra-rules"
REQUEST_TIMEOUT_SECONDS = 15
DEFAULT_HEADERS = {
    "User-Agent": "CymbalRegulatoryExplorer/0.1 (Public FINRA Compliance Demo)",
    "Accept": "text/html,application/xhtml+xml",
}

_NOTICE_PATH_RE = re.compile(r"/rules-guidance/notices/([a-z0-9-]+)$", re.IGNORECASE)
_RULE_REF_RE = re.compile(r"\b(?:FINRA\s+)?Rule\s+(\d{3,4}[A-Za-z0-9.-]*)\b", re.IGNORECASE)
_RULE_LINK_RE = re.compile(r"/rules-guidance/rulebooks/finra-rules/([a-z0-9-]+)", re.IGNORECASE)
_NOTICE_ID_CLEAN_RE = re.compile(r"[^a-z0-9-]", re.IGNORECASE)
_RULE_ID_CLEAN_RE = re.compile(r"[^a-z0-9.-]", re.IGNORECASE)


def _fetch_html(url: str) -> str:
    """Download public HTML from finra.org with a fixed 15-second timeout."""
    response = requests.get(
        url,
        headers=DEFAULT_HEADERS,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.text


def _normalize_whitespace(text: str) -> str:
    """Collapse repeated whitespace characters into single spaces."""
    return " ".join(text.split()).strip()


def list_recent_finra_notices(limit: int = 5) -> list[dict[str, str]]:
    """Fetch recent public FINRA regulatory notices from finra.org.

    Args:
        limit: Maximum number of notices to return (clamped between 1 and 20).

    Returns:
        A list of dictionaries containing notice_id, title, date, and url.
    """
    clamped_limit = max(1, min(int(limit), 20))
    try:
        html = _fetch_html(FINRA_NOTICES_URL)
    except requests.RequestException as exc:
        return [
            {
                "notice_id": "",
                "title": "",
                "date": "",
                "url": FINRA_NOTICES_URL,
                "status": "error",
                "detail": f"Failed to fetch FINRA notices page: {exc}",
            }
        ]

    soup = BeautifulSoup(html, "html.parser")
    notices: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"]).split("?")[0].rstrip("/")
        match = _NOTICE_PATH_RE.search(href)
        if not match:
            continue

        notice_id = match.group(1)
        if notice_id.lower() in {"archive", "feed", "notices"} or notice_id in seen_ids:
            continue

        title = _normalize_whitespace(anchor.get_text(" ", strip=True))
        if not title:
            continue

        date_text = ""
        row = anchor.find_parent(["tr", "article", "li", "div"])
        if row is not None:
            time_el = row.find("time")
            if time_el is not None:
                date_text = _normalize_whitespace(time_el.get_text(" ", strip=True))

        seen_ids.add(notice_id)
        notices.append(
            {
                "notice_id": notice_id,
                "title": title,
                "date": date_text,
                "url": urljoin(FINRA_BASE_URL, href),
                "status": "ok",
            }
        )
        if len(notices) >= clamped_limit:
            break

    if not notices:
        return [
            {
                "notice_id": "",
                "title": "",
                "date": "",
                "url": FINRA_NOTICES_URL,
                "status": "empty",
                "detail": "No notice links found on the FINRA notices page.",
            }
        ]
    return notices


def get_finra_notice_rules(notice_id: str) -> list[str]:
    """Extract referenced FINRA rule identifiers from a public FINRA notice page.

    Args:
        notice_id: Public FINRA notice identifier, such as '24-09' or '25-01'.

    Returns:
        A sorted list of unique FINRA rule identifiers (for example, 'FINRA Rule 3110').
    """
    slug = _NOTICE_ID_CLEAN_RE.sub("", notice_id.strip().lower())
    if not slug:
        return ["ERROR: notice_id must not be empty."]

    notice_url = f"{FINRA_NOTICES_URL}/{slug}"
    try:
        html = _fetch_html(notice_url)
    except requests.RequestException as exc:
        return [f"ERROR: Could not fetch FINRA notice {slug} ({notice_url}): {exc}"]

    soup = BeautifulSoup(html, "html.parser")
    found_rules: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        link_match = _RULE_LINK_RE.search(str(anchor["href"]))
        if link_match:
            rule_code = link_match.group(1).upper()
            found_rules.add(f"FINRA Rule {rule_code}")

    main_node = soup.find("main") or soup
    page_text = _normalize_whitespace(main_node.get_text(" ", strip=True))
    for text_match in _RULE_REF_RE.finditer(page_text):
        found_rules.add(f"FINRA Rule {text_match.group(1).upper()}")

    if not found_rules:
        return [f"No explicit FINRA rule references found on notice {slug}."]
    return sorted(found_rules)


def get_finra_rule_summary(rule_id: str) -> dict[str, str]:
    """Fetch the title and concise text excerpt of a public FINRA rule.

    Args:
        rule_id: FINRA rule number, such as '3110', '3310', or '4511'.

    Returns:
        A dictionary containing rule_id, title, url, summary, and status.
    """
    raw = re.sub(r"^\s*(?:FINRA\s+)?(?:Rule\s+)?", "", rule_id.strip(), flags=re.IGNORECASE)
    clean_id = _RULE_ID_CLEAN_RE.sub("", raw).lower()
    if not clean_id:
        return {
            "rule_id": rule_id,
            "title": "",
            "url": FINRA_RULEBOOK_BASE_URL,
            "summary": "",
            "status": "error: rule_id must not be empty",
        }

    rule_url = f"{FINRA_RULEBOOK_BASE_URL}/{clean_id}"
    try:
        html = _fetch_html(rule_url)
    except requests.RequestException as exc:
        return {
            "rule_id": clean_id,
            "title": "",
            "url": rule_url,
            "summary": f"Failed to fetch FINRA rule {clean_id}: {exc}",
            "status": "error",
        }

    soup = BeautifulSoup(html, "html.parser")
    heading = soup.find("h1")
    title = (
        _normalize_whitespace(heading.get_text(" ", strip=True))
        if heading is not None
        else f"FINRA Rule {clean_id}"
    )

    body_node = soup.find("main") or soup.find("article") or soup.body
    paragraphs: list[str] = []
    if body_node is not None:
        for para in body_node.find_all(["p", "li"]):
            text = _normalize_whitespace(para.get_text(" ", strip=True))
            if len(text) >= 25:
                paragraphs.append(text)
            if sum(len(item) for item in paragraphs) >= 2400:
                break

    summary_text = "\n".join(paragraphs)[:2400].strip()
    if not summary_text:
        summary_text = "Rule page loaded, but no structured text paragraphs were extracted."

    return {
        "rule_id": clean_id,
        "title": title,
        "url": rule_url,
        "summary": summary_text,
        "status": "ok",
    }
