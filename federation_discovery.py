import html as html_lib
import re
from urllib.parse import urljoin, urlparse
import requests

_HDRS = {"User-Agent": "SmartStake-FederationDiscovery/3.0"}

def discover_candidate_domains(league_hint: str, home_team: str, away_team: str) -> list[tuple[str, str]]:
    queries = [q.strip() for q in (league_hint, f"{home_team} {away_team} league", f"{home_team} football league", f"{away_team} football league") if str(q or "").strip()]
    candidates, seen_urls = [], set()

    for q in dict.fromkeys(queries):
        for lang in ("en", "fr"):
            try:
                sr = requests.get(f"https://{lang}.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json"}, headers=_HDRS, timeout=8)
                hits = ((sr.json() or {}).get("query") or {}).get("search") or [] if sr.status_code == 200 else []
                for h in hits:
                    title = str(h.get("title") or "")
                    if not title:
                        continue
                    pp = requests.get(f"https://{lang}.wikipedia.org/w/api.php", params={"action": "query", "titles": title, "prop": "pageprops", "format": "json"}, headers=_HDRS, timeout=8)
                    pages = ((pp.json() or {}).get("query") or {}).get("pages") or {}
                    qid = next((p.get("pageprops", {}).get("wikibase_item") for p in pages.values() if p.get("pageprops", {}).get("wikibase_item")), "")
                    if not qid:
                        continue
                    wd = requests.get("https://wikidata.org", params={"action": "wbgetentities", "ids": qid, "props": "claims|labels", "format": "json"}, headers=_HDRS, timeout=8)
                    ent = ((wd.json() or {}).get("entities") or {}).get(qid, {})
                    for c in (ent.get("claims") or {}).get("P856") or []:
                        site_url = str(c.get("mainsnak", {}).get("datavalue", {}).get("value") or "").strip()
                        if site_url.startswith("http") and site_url not in seen_urls:
                            seen_urls.add(site_url)
                            lbl = (ent.get("labels", {}).get("fr", {}) or ent.get("labels", {}).get("en", {})).get("value") or title
                            candidates.append((site_url, lbl))
                            if len(candidates) >= 4:
                                return candidates
            except Exception:
                continue
    return candidates

def crawl_official_feeds(base_url: str) -> tuple[list[str], list[tuple[str, str]]]:
    ics_urls, html_urls = [], []
    parsed_base = urlparse(base_url)
    root = f"{parsed_base.scheme}://{parsed_base.netloc}"
    candidates = [base_url] + [urljoin(root, p) for p in ("/fixtures", "/results", "/calendar", "/schedule", "/matches", "/calendrier", "/resultats")]
    visited = set()

    for url in candidates:
        if url in visited:
            continue
        visited.add(url)
        try:
            r = requests.get(url, headers=_HDRS, timeout=9)
            if r.status_code != 200:
                continue
            if "text/calendar" in str(r.headers.get("Content-Type") or "").lower() or "BEGIN:VCALENDAR" in r.text[:400]:
                if url not in ics_urls:
                    ics_urls.append(url)
                continue
            html_urls.append((url, r.text))
            for raw_href in re.findall(r"""(?:href|src|data-url)=["']([^"'#]+)["']""", r.text, re.I):
                full = urljoin(url, html_lib.unescape(raw_href.strip()))
                if full.startswith("webcal://"):
                    full = "https://" + full[len("webcal://"):]
                low = full.lower()
                if any(tok in low for tok in (".ics", "ical", "ecal", "fixtur.es")) and full not in ics_urls:
                    ics_urls.append(full)
                elif urlparse(full).netloc == parsed_base.netloc and any(k in low for k in ("result", "fixture", "match", "calend", "schedule")):
                    if full not in candidates and len(candidates) < 16:
                        candidates.append(full)
            if len(ics_urls) >= 3:
                break
        except Exception:
            continue
    return ics_urls, html_urls
