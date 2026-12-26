import difflib
import html as html_lib
import re
from urllib.parse import urljoin, urlparse
import requests
import pandas as pd
import streamlit as st
from federation_parse import norm_txt, parse_ics_matches, parse_dated_html_matches

_HDRS = {"User-Agent": "SmartStake-FederationBot/2.1 (Auto-Discovery Official Sync)"}

def _discover_official_domain(league_hint: str, home_team: str, away_team: str) -> tuple[str, str]:
    queries = [q for q in (league_hint, f"{home_team} league", f"{away_team} football league") if str(q or "").strip()]
    for q in queries:
        for lang in ("en", "fr"):
            try:
                sr = requests.get(
                    f"https://{lang}.wikipedia.org/w/api.php",
                    params={"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json"},
                    headers=_HDRS,
                    timeout=8,
                )
                hits = ((sr.json() or {}).get("query") or {}).get("search") or [] if sr.status_code == 200 else []
                for h in hits:
                    title = str(h.get("title") or "")
                    if not title:
                        continue
                    pp = requests.get(
                        f"https://{lang}.wikipedia.org/w/api.php",
                        params={"action": "query", "titles": title, "prop": "pageprops", "format": "json"},
                        headers=_HDRS,
                        timeout=8,
                    )
                    pages = ((pp.json() or {}).get("query") or {}).get("pages") or {}
                    qid = next((p.get("pageprops", {}).get("wikibase_item") for p in pages.values() if p.get("pageprops", {}).get("wikibase_item")), "")
                    if not qid:
                        continue
                    wd = requests.get(
                        "https://wikidata.org",
                        params={"action": "wbgetentities", "ids": qid, "props": "claims|labels", "format": "json"},
                        headers=_HDRS,
                        timeout=8,
                    )
                    ent = ((wd.json() or {}).get("entities") or {}).get(qid, {})
                    claims = (ent.get("claims") or {}).get("P856") or []
                    for c in claims:
                        site_url = str(c.get("mainsnak", {}).get("datavalue", {}).get("value") or "").strip()
                        if site_url.startswith("http"):
                            lbl = (ent.get("labels", {}).get("fr", {}) or ent.get("labels", {}).get("en", {})).get("value") or title
                            return site_url, lbl
            except Exception:
                continue
    return "", ""

def _crawl_official_feeds(base_url: str) -> tuple[list[str], list[tuple[str, str]]]:
    ics_urls, html_urls = [], []
    parsed_base = urlparse(base_url)
    root = f"{parsed_base.scheme}://{parsed_base.netloc}"
    candidates = [
        base_url,
        urljoin(root, "/fixtures"),
        urljoin(root, "/results"),
        urljoin(root, "/calendar"),
        urljoin(root, "/schedule"),
        urljoin(root, "/matches"),
        urljoin(root, "/calendrier"),
        urljoin(root, "/resultats"),
    ]
    visited = set()

    def _scan_links(page_url: str, body: str):
        for raw_href in re.findall(r"""(?:href|src|data-url)=["']([^"'#]+)["']""", body, re.I):
            full = urljoin(page_url, html_lib.unescape(raw_href.strip()))
            if full.startswith("webcal://"):
                full = "https://" + full[len("webcal://"):]
            low = full.lower()
            if any(tok in low for tok in (".ics", "ical", "ecal", "fixtur.es")):
                if full not in ics_urls:
                    ics_urls.append(full)
            elif urlparse(full).netloc == parsed_base.netloc and any(k in low for k in ("result", "fixture", "match", "calend", "schedule")):
                if full not in candidates and len(candidates) < 16:
                    candidates.append(full)

    for url in candidates:
        if url in visited:
            continue
        visited.add(url)
        try:
            r = requests.get(url, headers=_HDRS, timeout=9)
            if r.status_code != 200:
                continue
            ctype = str(r.headers.get("Content-Type") or "").lower()
            if "text/calendar" in ctype or "BEGIN:VCALENDAR" in r.text[:400]:
                if url not in ics_urls:
                    ics_urls.append(url)
                continue
            html_urls.append((url, r.text))
            _scan_links(url, r.text)
            if len(ics_urls) >= 3:
                break
        except Exception:
            continue

    return ics_urls, html_urls

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_federation_official_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    site_url, fed_label = _discover_official_domain(league_hint, home_team, away_team)
    if not site_url:
        return pd.DataFrame(), ""

    ics_urls, html_pages = _crawl_official_feeds(site_url)
    rows = []
    for i_url in ics_urls:
        try:
            ri = requests.get(i_url, headers=_HDRS, timeout=10)
            if ri.status_code == 200:
                rows.extend(parse_ics_matches(ri.text))
        except Exception:
            continue

    if len(rows) < 8 and html_pages:
        rows.extend(parse_dated_html_matches(html_pages))

    if len(rows) < 8:
        return pd.DataFrame(), fed_label

    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams:
            best_t, best_sc = max(
                ((c, difflib.SequenceMatcher(None, norm_txt(u_name), norm_txt(c)).ratio()) for c in teams),
                key=lambda x: x[1],
                default=("", 0.0),
            )
            if best_t and best_sc >= 0.62:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

    df.attrs["source"] = f"Portail Officiel ({fed_label})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, fed_label

