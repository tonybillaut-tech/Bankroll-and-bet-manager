import difflib
import io
import re
import requests
import pandas as pd
import streamlit as st

_HDRS = {"User-Agent": "SmartStake-WikiBot/1.0 (contact@smartstake.app)"}

_WIKI_QUERIES = {
    "botola": ["Championnat du Maroc de football", "Botola Pro"],
    "maroc": ["Championnat du Maroc de football", "Botola Pro"],
    "algerie": ["Championnat d'Algérie de football", "Algerian Ligue Professionnelle 1"],
    "tunisie": ["Championnat de Tunisie de football", "Tunisian Ligue Professionnelle 1"],
    "egypte": ["Championnat d'Égypte de football", "Egyptian Premier League"],
    "saudi": ["Championnat d'Arabie saoudite de football", "Saudi Pro League"],
    "arabie": ["Championnat d'Arabie saoudite de football", "Saudi Pro League"],
    "qatar": ["Championnat du Qatar de football", "Qatar Stars League"],
    "emirats": ["Championnat des Émirats arabes unis de football", "UAE Pro League"],
    "eau": ["Championnat des Émirats arabes unis de football", "UAE Pro League"],
    "coree": ["Championnat de Corée du Sud de football", "K League 1"],
    "colombie": ["Championnat de Colombie de football", "Categoría Primera A"],
    "chili": ["Championnat du Chili de football", "Chilean Primera División"],
}

def _norm(txt: str) -> str:
    s = "".join(c for c in str(txt or "").lower().strip() if c.isalnum() or c == " ").strip()
    return s.replace("nn", "n").replace("tt", "t").replace("ll", "l")

def _search_wiki_titles(query: str, lang: str = "fr") -> list[str]:
    ep = f"https://{lang}.wikipedia.org/w/api.php"
    try:
        r = requests.get(
            ep,
            params={"action": "opensearch", "search": query, "limit": 5, "format": "json"},
            headers=_HDRS,
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and len(data) >= 2:
                return [str(t) for t in data[1]]
    except Exception:
        pass
    return []

def _fetch_wiki_html(title: str, lang: str = "fr") -> str:
    ep = f"https://{lang}.wikipedia.org/w/api.php"
    try:
        r = requests.get(
            ep,
            params={"action": "parse", "page": title, "prop": "text", "format": "json"},
            headers=_HDRS,
            timeout=12,
        )
        if r.status_code == 200:
            return str(((r.json() or {}).get("parse") or {}).get("text", {}).get("*", ""))
    except Exception:
        pass
    return ""

def _extract_matches_from_tables(html: str, season_year: int) -> list[dict]:
    if not html:
        return []
    try:
        tables = pd.read_html(io.StringIO(html))
    except Exception:
        return []

    rows = []
    score_re = re.compile(r"^\s*(\d{1,2})\s*[-–—:]\s*(\d{1,2})\s*$")
    for tbl in tables:
        if tbl.shape[0] < 6 or tbl.shape[1] < 6:
            continue
        # Détection d'une matrice croisée Domicile (lignes) x Extérieur (colonnes)
        first_col = [str(x).strip() for x in tbl.iloc[:, 0]]
        cols = [str(c).strip() for c in tbl.columns[1:]]
        if len(first_col) < 6 or len(cols) < 6:
            continue
        valid_scores = 0
        temp_rows = []
        for r_idx, h_team in enumerate(first_col):
            if not h_team or h_team.lower() in ("nan", "équipe", "team", "domicile \\ extérieur"):
                continue
            for c_idx, a_team in enumerate(cols):
                if r_idx == c_idx or not a_team or a_team.lower().startswith("unnamed"):
                    continue
                cell = str(tbl.iloc[r_idx, c_idx + 1]).strip()
                m = score_re.match(cell)
                if m:
                    hg, ag = int(m.group(1)), int(m.group(2))
                    valid_scores += 1
                    temp_rows.append({
                        "Date": f"{season_year}-01-{min(28, (len(temp_rows) % 28) + 1):02d}",
                        "HomeTeam": re.sub(r"\[.*?\]", "", h_team).strip(),
                        "AwayTeam": re.sub(r"\[.*?\]", "", a_team).strip(),
                        "FTHG": hg,
                        "FTAG": ag,
                        "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
                    })
        if valid_scores >= 10:
            rows.extend(temp_rows)
    return rows

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_wiki_league_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    low = _norm(f"{league_hint} {home_team} {away_team}")
    base_queries = []
    for kw, q_list in _WIKI_QUERIES.items():
        if kw in low:
            base_queries.extend(q_list)
    if not base_queries and league_hint:
        base_queries.append(league_hint.strip())
    if not base_queries:
        return pd.DataFrame(), ""

    all_rows, found_title = [], ""
    for sz_lbl, yr in (("2025-2026", 2026), ("2024-2025", 2025), ("2026", 2026), ("2025", 2025)):
        for bq in base_queries:
            lang = "fr" if any(w in bq.lower() for w in ("championnat", "maroc", "algérie", "tunisie", "égypte")) else "en"
            titles = _search_wiki_titles(f"{bq} {sz_lbl}", lang=lang)
            for t in titles[:2]:
                if any(y in t for y in ("2024", "2025", "2026")):
                    html = _fetch_wiki_html(t, lang=lang)
                    parsed = _extract_matches_from_tables(html, yr)
                    if parsed:
                        all_rows.extend(parsed)
                        found_title = t
                        break
            if len(all_rows) >= 20:
                break
        if len(all_rows) >= 20:
            break

    if not all_rows:
        return pd.DataFrame(), found_title

    df = pd.DataFrame(all_rows).drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).reset_index(drop=True)
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams:
            best_t, best_sc = max(
                ((c, difflib.SequenceMatcher(None, _norm(u_name), _norm(c)).ratio()) for c in teams),
                key=lambda x: x[1],
                default=("", 0.0),
            )
            if best_t and best_sc >= 0.35:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

    df.attrs["source"] = f"Wikipedia ({found_title})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, found_title
