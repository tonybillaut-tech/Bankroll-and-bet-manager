import html as html_lib
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
import requests
import pandas as pd
import streamlit as st
from news_results_parser import norm_txt, extract_scores_from_headline, unify_team_aliases

_RSS_HDRS = {"User-Agent": "SmartStake-PressBot/2.4 (Universal Sports RSS Parser)"}

_REGION_LOCALES = [
    (("portug", "chaves", "torreense", "benfica", "porto", "sporting", "braga", "guimaraes", "boavista", "famalicao", "estoril", "arouca", "moreirense", "farense", "gil vicente", "rio ave", "vizela", "tondela", "maritimo", "leixoes", "penafiel", "feirense", "mafra", "alverca", "felgueiras", "oliveirense", "portimonense", "academico", "leiria"), ("pt-PT", "PT", "PT:pt-150")),
    (("maroc", "botola", "casablanca", "rabat", "tanger", "berkane", "jadidi", "jadida", "wydad", "raja", "agadir", "fes", "tetouan", "safi", "meknes", "alger", "tunisie", "tunis", "afrique", "senegal", "cote d ivoire"), ("fr-MA", "MA", "MA:fr")),
    (("austral", "melbourne", "sydney", "adelaide", "auckland", "perth", "brisbane", "new zealand"), ("en-AU", "AU", "AU:en")),
    (("saudi", "arabie", "riyadh", "hilal", "nassr", "ittihad", "ahli", "emirats", "eau", "uae", "dubai", "abu dhabi", "qatar", "doha"), ("en-AE", "AE", "AE:en")),
    (("colomb", "bogota", "medellin", "chili", "chile", "santiago", "perou", "peru", "lima", "argentin", "boca", "river", "mexi", "liga mx"), ("es-419", "AR", "AR:es-419")),
    (("bresil", "brazil", "brasileirao", "flamengo", "palmeiras", "corinthians", "sao paulo"), ("pt-BR", "BR", "BR:pt-419")),
    (("japon", "japan", "j league", "tokyo", "osaka", "coree", "korea", "k league", "seoul"), ("en-SG", "SG", "SG:en")),
]

_TEAM_QUERY_EXPANSIONS = {
    "difaa hassani el jadidi": '"Difaa El Jadida" OR "DHJ" OR "El Jadida"',
    "rsb berkane": '"RS Berkane" OR "Renaissance Berkane" OR "RSB Berkane"',
}

def _pick_locales(hint_blob: str) -> list[tuple[str, str, str]]:
    low = norm_txt(hint_blob)
    picked = []
    for kws, loc in _REGION_LOCALES:
        if any(k in low for k in kws) and loc not in picked:
            picked.append(loc)
    for fallback in (("en-GB", "GB", "GB:en"), ("fr", "FR", "FR:fr")):
        if fallback not in picked:
            picked.append(fallback)
    return picked[:3]

def _query_google_news_rss(query: str, hl: str, gl: str, ceid: str) -> list[tuple[datetime, str]]:
    host = "news.google." + "com"
    url = f"https://{host}/rss/search?q={quote_plus(query)}&hl={hl}&gl={gl}&ceid={ceid}"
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
    is_pt = any(loc[0].startswith("pt") for loc in locales)
    is_ma = any(loc[1] == "MA" for loc in locales)

    kw_res = "resultado OR resumo OR jornada OR vence OR empata OR perde OR zerozero" if is_pt else ("resultat OR score OR botola OR journee OR bat" if is_ma else "result OR score OR resultat OR resultado")
    queries = []
    for tm in (home_team, away_team):
        clean_tm = str(tm or "").strip()
        if clean_tm:
            q_tm = _TEAM_QUERY_EXPANSIONS.get(norm_txt(clean_tm), f'"{clean_tm}"')
            queries.append(f"({q_tm}) ({kw_res})")
    if is_pt:
        queries.append('"Liga Portugal 2" (jornada OR resultado OR resumo)')
    elif is_ma:
        queries.append('"Botola Pro" (resultat OR score OR journee)')
    elif hint_clean:
        queries.append(f'"{hint_clean}" ({kw_res})')

    if not queries:
        return pd.DataFrame(), "Presse RSS: requête vide"

    articles = []
    for q in queries[:4]:
        for hl, gl, ceid in locales[:2]:
            articles.extend(_query_google_news_rss(q, hl=hl, gl=gl, ceid=ceid))

    rows = []
    for dt_pub, blob in articles:
        rows.extend(extract_scores_from_headline(dt_pub, blob))

    if len(rows) < 3:
        return pd.DataFrame(), f"Presse RSS ({len(rows)} score(s))"

    df = pd.DataFrame(rows)
    df = unify_team_aliases(df, home_team, away_team)
    df = df[df["Date"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$")]
    df = df.drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).sort_values("Date").reset_index(drop=True)

    # Équilibrer si un club sur-représenté (ex: coupes continentales) crée un écart > 10 matchs
    c_home = int((df["HomeTeam"] == home_team).sum() + (df["AwayTeam"] == home_team).sum())
    c_away = int((df["HomeTeam"] == away_team).sum() + (df["AwayTeam"] == away_team).sum())
    if c_home >= 4 and c_away > c_home + 10:
        mask_away = (df["HomeTeam"] == away_team) | (df["AwayTeam"] == away_team)
        keep_away = df[mask_away].tail(c_home + 6)
        df = pd.concat([df[~mask_away], keep_away]).sort_values("Date").reset_index(drop=True)
    elif c_away >= 4 and c_home > c_away + 10:
        mask_home = (df["HomeTeam"] == home_team) | (df["AwayTeam"] == home_team)
        keep_home = df[mask_home].tail(c_away + 6)
        df = pd.concat([df[~mask_home], keep_home]).sort_values("Date").reset_index(drop=True)

    lbl = f"Presse Sportive RSS ({hint_clean or home_team})"
    df.attrs["source"] = lbl
    df.attrs["last_date"] = str(df["Date"].iloc[-1]) if len(df) > 0 else ""
    return df, lbl

