import html as html_lib
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
import requests
import pandas as pd
import streamlit as st
from news_results_parser import norm_txt, distinctive_tokens, extract_scores_from_headline, unify_team_aliases

_RSS_HDRS = {"User-Agent": "SmartStake-PressBot/3.3 (Universal Autonomous Sports RSS)"}

_REGION_LOCALES = [
    (("maroc", "botola", "morocc", "wydad", "raja", "temara", "jadida", "berkane", "far rabat"), ("fr-MA", "MA", "MA:fr"), ("ar-MA", "MA", "MA:ar")),
    (("alger", "tunisie", "senegal", "ivoire", "afrique", "caf"), ("fr-MA", "MA", "MA:fr"), ("ar-EG", "EG", "EG:ar")),
    (("saudi", "arabie", "emirats", "uae", "qatar", "pro league", "hilal", "nassr"), ("ar-AE", "AE", "AE:ar"), ("en-AE", "AE", "AE:en")),
    (("egypt", "egypte", "ahly", "zamalek"), ("ar-EG", "EG", "EG:ar"), ("en-GB", "GB", "GB:en")),
    (("portug", "liga portugal", "segunda liga", "primeira liga"), ("pt-PT", "PT", "PT:pt-150"), ("en-GB", "GB", "GB:en")),
    (("austral", "new zealand", "a league"), ("en-AU", "AU", "AU:en"), ("en-GB", "GB", "GB:en")),
    (("colomb", "chili", "chile", "perou", "peru", "argentin", "mexi", "liga mx", "primera"), ("es-419", "AR", "AR:es-419"), ("en-GB", "GB", "GB:en")),
    (("bresil", "brazil", "brasileirao", "serie a"), ("pt-BR", "BR", "BR:pt-419"), ("en-GB", "GB", "GB:en")),
    (("japon", "japan", "j league", "coree", "korea", "k league"), ("en-SG", "SG", "SG:en"), ("en-GB", "GB", "GB:en")),
]

def _pick_locales(hint_blob: str) -> list[tuple[str, str, str]]:
    low = norm_txt(hint_blob)
    picked = []
    for kws, loc1, loc2 in _REGION_LOCALES:
        if any(k in low for k in kws):
            for loc in (loc1, loc2):
                if loc not in picked:
                    picked.append(loc)
    for fallback in (("fr", "FR", "FR:fr"), ("en-GB", "GB", "GB:en")):
        if fallback not in picked:
            picked.append(fallback)
    return picked[:3]

def _build_smart_team_query(team_name: str) -> str:
    clean = str(team_name or "").strip()
    toks = distinctive_tokens(clean)
    if len(toks) >= 2:
        t_last = toks[-1]
        alt_last = f" OR {t_last[:-1]}a" if t_last.endswith("i") and len(t_last) >= 5 else ""
        return f'"{clean}" OR ({toks[0]} {t_last}){alt_last}'
    if len(toks) == 1:
        return f'"{clean}" OR {toks[0]}'
    return f'"{clean}"'

def _query_google_news_rss(query: str, hl: str, gl: str, ceid: str, max_age_days: int = 210) -> list[tuple[datetime, str]]:
    host = "news.google." + "com"
    q_scoped = f"{query} when:{max_age_days}d"
    url = f"https://{host}/rss/search?q={quote_plus(q_scoped)}&hl={hl}&gl={gl}&ceid={ceid}"
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    out = []
    try:
        r = requests.get(url, headers=_RSS_HDRS, timeout=10)
        if r.status_code != 200 or "<item>" not in r.text:
            return []
        root = ET.fromstring(r.text)
        for item in root.findall(".//item"):
            title = str(item.findtext("title") or "").strip()
            title_main = title.rsplit(" - ", 1)[0].strip()
            desc = str(item.findtext("description") or "").strip()
            pub_raw = str(item.findtext("pubDate") or "").strip()
            if not pub_raw:
                continue
            try:
                dt_pub = parsedate_to_datetime(pub_raw)
                if dt_pub.tzinfo is None:
                    dt_pub = dt_pub.replace(tzinfo=timezone.utc)
                if dt_pub < cutoff:
                    continue
            except Exception:
                continue
            clean_desc = html_lib.unescape(re.sub(r"<[^>]+>", " ", desc))
            out.append((dt_pub, f"{title_main} | {clean_desc}"))
    except Exception:
        pass
    return out

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_news_results_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    hint_clean = str(league_hint or "").strip()
    locales = _pick_locales(f"{hint_clean} {home_team} {away_team}")
    kw_res = "(score OR result OR resultat OR resultado OR jornada OR journee OR نتيجة OR مباراة OR البطولة) -friendly -amical -women -feminin -u21 -u23"

    queries = []
    for tm in (home_team, away_team):
        if str(tm or "").strip():
            queries.append(f"({_build_smart_team_query(tm)}) {kw_res}")
    if any(k in norm_txt(f"{hint_clean} {home_team} {away_team}") for k in ("maroc", "botola", "wydad", "raja", "temara")):
        queries.append(f'("Botola Pro" OR "البطولة الاحترافية" OR "كأس العرش") {kw_res}')
    elif hint_clean:
        queries.append(f'"{hint_clean}" {kw_res}')

    if not queries:
        return pd.DataFrame(), "Presse RSS: requête vide"

    articles = []
    for q in queries[:3]:
        for hl, gl, ceid in locales[:3]:
            articles.extend(_query_google_news_rss(q, hl=hl, gl=gl, ceid=ceid))

    rows = []
    for dt_pub, blob in articles:
        rows.extend(extract_scores_from_headline(dt_pub, blob))

    if len(rows) < 3:
        return pd.DataFrame(), f"Presse RSS ({len(rows)} score(s))"

    df = unify_team_aliases(pd.DataFrame(rows), home_team, away_team)
    if df is None or df.empty:
        return pd.DataFrame(), "Presse RSS (0 match valide)"

    df = df[df["Date"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$")]
    df = df.drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).sort_values("Date").reset_index(drop=True)

    lbl = f"Presse Sportive RSS ({hint_clean or home_team})"
    df.attrs["source"] = lbl
    df.attrs["last_date"] = str(df["Date"].iloc[-1]) if len(df) > 0 else ""
    return df, lbl

