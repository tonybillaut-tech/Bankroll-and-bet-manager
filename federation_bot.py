import difflib
import re
import unicodedata
from datetime import datetime, timezone
import requests
import pandas as pd
import streamlit as st

_HDRS = {"User-Agent": "SmartStake-FederationBot/1.0 (Official Calendar Sync)"}

# Flux calendriers officiels (.ics / webcal convertis en https) par compétition
_FED_FEEDS = {
    "australie": ("A-League Men (Football Australia)", [
        "https://ecal.com",
        "https://fixtur.es",
    ]),
    "a league": ("A-League Men (Football Australia)", [
        "https://ecal.com",
        "https://fixtur.es",
    ]),
    "galles": ("Cymru Premier (FAW)", [
        "https://fixtur.es",
    ]),
    "cymru": ("Cymru Premier (FAW)", [
        "https://fixtur.es",
    ]),
    "saudi": ("Saudi Pro League (SAFF)", [
        "https://fixtur.es",
    ]),
    "arabie": ("Saudi Pro League (SAFF)", [
        "https://fixtur.es",
    ]),
    "emirats": ("UAE Pro League (UAEFA)", [
        "https://fixtur.es",
    ]),
    "eau": ("UAE Pro League (UAEFA)", [
        "https://fixtur.es",
    ]),
    "botola": ("Botola Pro (FRMF)", [
        "https://fixtur.es",
    ]),
    "maroc": ("Botola Pro (FRMF)", [
        "https://fixtur.es",
    ]),
    "qatar": ("Qatar Stars League (QFA)", [
        "https://fixtur.es",
    ]),
    "coree": ("K League 1 (KFA)", [
        "https://fixtur.es",
    ]),
    "colombie": ("Categoría Primera A (Dimayor)", [
        "https://fixtur.es",
    ]),
    "chili": ("Primera División (ANFP)", [
        "https://fixtur.es",
    ]),
}

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", "".join(c for c in s.lower().strip() if c.isalnum() or c == " ")).strip()

def _parse_ics_dt(raw: str) -> datetime | None:
    s = str(raw or "").strip().split(":")[-1]
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})Z?)?$", s)
    if not m:
        return None
    yr, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hh = int(m.group(4) or 12)
    mm = int(m.group(5) or 0)
    try:
        return datetime(yr, mo, dy, hh, mm, tzinfo=timezone.utc)
    except ValueError:
        return None

def _parse_ics_matches(ics_text: str) -> list[dict]:
    if not ics_text or "BEGIN:VEVENT" not in ics_text:
        return []
    unfolded = re.sub(r"\r?\n[ \t]", "", ics_text)
    now_utc = datetime.now(timezone.utc)
    score_pat = re.compile(r"^(.+?)\s+(\d{1,2})\s*[-–:]\s*(\d{1,2})\s+(.+)$")
    vs_pat = re.compile(r"^(.+?)\s+(?:vs\.?|-|–)\s+(.+)$", re.I)
    desc_score = re.compile(r"\b(\d{1,2})\s*[-–:]\s*(\d{1,2})\b")

    rows = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, re.S):
        dt_m = re.search(r"^DTSTART[^:]*:([^\r\n]+)", block, re.M)
        sum_m = re.search(r"^SUMMARY[^:]*:([^\r\n]+)", block, re.M)
        desc_m = re.search(r"^DESCRIPTION[^:]*:([^\r\n]+)", block, re.M)
        if not dt_m or not sum_m:
            continue
        dt_ev = _parse_ics_dt(dt_m.group(1))
        if not dt_ev or dt_ev > now_utc:
            continue

        summary = sum_m.group(1).replace("\\,", ",").replace("\\;", ";").strip()
        summary = re.sub(r"^\[[^\]]+\]\s*", "", summary).strip()
        desc = (desc_m.group(1) if desc_m else "").replace("\\n", " ").strip()

        h_team = a_team = ""
        hg = ag = None
        ms = score_pat.match(summary)
        if ms:
            h_team, hg, ag, a_team = ms.group(1).strip(), int(ms.group(2)), int(ms.group(3)), ms.group(4).strip()
        else:
            mv = vs_pat.match(summary)
            md = desc_score.search(desc)
            if mv and md:
                h_team, a_team = mv.group(1).strip(), mv.group(2).strip()
                hg, ag = int(md.group(1)), int(md.group(2))

        if not h_team or not a_team or hg is None or ag is None or _norm(h_team) == _norm(a_team):
            continue

        rows.append({
            "Date": dt_ev.strftime("%Y-%m-%d"),
            "HomeTeam": h_team,
            "AwayTeam": a_team,
            "FTHG": hg,
            "FTAG": ag,
            "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
        })
    return rows

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_federation_official_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    low = _norm(f"{league_hint} {home_team} {away_team}")
    matched_feed = None
    for kw, feed_info in _FED_FEEDS.items():
        ok = bool(re.search(rf"\b{re.escape(kw)}\b", low)) if len(kw) <= 4 else (kw in low)
        if ok:
            matched_feed = feed_info
            break

    if not matched_feed:
        return pd.DataFrame(), ""

    fed_label, urls = matched_feed
    for url in urls:
        try:
            r = requests.get(url, headers=_HDRS, timeout=12)
            if r.status_code != 200:
                continue
            rows = _parse_ics_matches(r.text)
            if len(rows) < 8:
                continue
            df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
            teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
            for u_name in (home_team, away_team):
                if u_name and u_name not in teams:
                    best_t, best_sc = max(
                        ((c, difflib.SequenceMatcher(None, _norm(u_name), _norm(c)).ratio()) for c in teams),
                        key=lambda x: x[1],
                        default=("", 0.0),
                    )
                    if best_t and best_sc >= 0.62:
                        df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                        df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

            df.attrs["source"] = f"Calendrier Officiel ({fed_label})"
            df.attrs["last_date"] = str(df["Date"].iloc[-1])
            return df, fed_label
        except Exception:
            continue

    return pd.DataFrame(), fed_label
