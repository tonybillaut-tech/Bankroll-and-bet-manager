import json
import html as html_lib
import re
from urllib.parse import urljoin, urlparse
import requests
import pandas as pd
import streamlit as st
from federation_parse import norm_txt, parse_ics_matches, parse_dated_html_matches

_HDRS = {"User-Agent": "SmartStake-ClubBot/1.0 (Official Club Results Sync)"}

def _find_club_website(team_name: str) -> str:
    clean = str(team_name or "").strip()
    if not clean:
        return ""
    for query in (f"{clean} football club", clean):
        for lang in ("en", "fr"):
            try:
                sr = requests.get(
                    f"https://{lang}.wikipedia.org/w/api.php",
                    params={"action": "query", "list": "search", "srsearch": query, "srlimit": 3, "format": "json"},
                    headers=_HDRS,
                    timeout=8,
                )
                hits = ((sr.json() or {}).get("query") or {}).get("search") or [] if sr.status_code == 200 else []
                for h in hits:
                    title = str(h.get("title") or "")
                    if not title or any(w in title.lower() for w in ("women", "féminin", "femenino", "u21", "u19", "reserve")):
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
                        params={"action": "wbgetentities", "ids": qid, "props": "claims", "format": "json"},
                        headers=_HDRS,
                        timeout=8,
                    )
                    claims = (((wd.json() or {}).get("entities") or {}).get(qid, {}).get("claims") or {}).get("P856") or []
                    for c in claims:
                        u = str(c.get("mainsnak", {}).get("datavalue", {}).get("value") or "").strip()
                        if u.startswith("http"):
                            return u
            except Exception:
                continue
    return ""

def _parse_jsonld_events(html_body: str) -> list[dict]:
    rows = []
    for raw_js in re.findall(r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""", html_body, re.S | re.I):
        try:
            data = json.loads(raw_js.strip())
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
                continue
            if not isinstance(item, dict):
                continue
            if "@graph" in item:
                stack.append(item["@graph"])
            if str(item.get("@type") or "") != "SportsEvent":
                continue
            dt_s = str(item.get("startDate") or "")[:10]
            ht = str((item.get("homeTeam") or {}).get("name") if isinstance(item.get("homeTeam"), dict) else (item.get("homeTeam") or "")).strip()
            at = str((item.get("awayTeam") or {}).get("name") if isinstance(item.get("awayTeam"), dict) else (item.get("awayTeam") or "")).strip()
            res_txt = str(item.get("result") or item.get("description") or item.get("name") or "")
            ms = re.search(r"\b(\d{1,2})\s*[-–:]\s*(\d{1,2})\b", res_txt)
            if len(dt_s) == 10 and ht and at and ms and norm_txt(ht) != norm_txt(at):
                hg, ag = int(ms.group(1)), int(ms.group(2))
                rows.append({"Date": dt_s, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})
    return rows

def _scrape_single_club(base_url: str, target_team: str) -> list[dict]:
    parsed = urlparse(base_url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    pages = [base_url, urljoin(root, "/results"), urljoin(root, "/fixtures"), urljoin(root, "/matches"), urljoin(root, "/calendrier"), urljoin(root, "/resultats")]
    ics_links, html_pages, rows = [], [], []
    visited = set()

    for url in pages:
        if url in visited:
            continue
        visited.add(url)
        try:
            r = requests.get(url, headers=_HDRS, timeout=8)
            if r.status_code != 200:
                continue
            rows.extend(_parse_jsonld_events(r.text))
            html_pages.append((url, r.text))
            for href in re.findall(r"""(?:href|src|data-url)=["']([^"'#]+)["']""", r.text, re.I):
                full = urljoin(url, html_lib.unescape(href.strip()))
                if full.startswith("webcal://"):
                    full = "https://" + full[len("webcal://"):]
                if any(k in full.lower() for k in (".ics", "ical", "ecal", "fixtur.es")) and full not in ics_links:
                    ics_links.append(full)
        except Exception:
            continue

    for i_url in ics_links[:2]:
        try:
            ri = requests.get(i_url, headers=_HDRS, timeout=8)
            if ri.status_code == 200:
                rows.extend(parse_ics_matches(ri.text))
        except Exception:
            continue

    if len(rows) < 5 and html_pages:
        rows.extend(parse_dated_html_matches(html_pages))

    tk = norm_txt(target_team)
    for r in rows:
        if tk and tk in norm_txt(r["HomeTeam"]):
            r["HomeTeam"] = target_team
        elif tk and tk in norm_txt(r["AwayTeam"]):
            r["AwayTeam"] = target_team
    return rows

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_clubs_official_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    u_h = _find_club_website(home_team)
    u_a = _find_club_website(away_team)
    if not u_h and not u_a:
        return pd.DataFrame(), ""

    rows = []
    found_sites = []
    if u_h:
        rows.extend(_scrape_single_club(u_h, home_team))
        found_sites.append(urlparse(u_h).netloc)
    if u_a:
        rows.extend(_scrape_single_club(u_a, away_team))
        found_sites.append(urlparse(u_a).netloc)

    if len(rows) < 6:
        return pd.DataFrame(), " + ".join(found_sites)

    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    lbl = f"Clubs ({' & '.join(found_sites)})"
    df.attrs["source"] = lbl
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lbl
