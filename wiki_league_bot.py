import difflib
import html as html_lib
import re
import unicodedata
import requests
import pandas as pd
import streamlit as st

_HDRS = {"User-Agent": "SmartStake-WikiBot/2.5 (https://smartstake.app)"}

_WIKI_QUERIES = {
    "galles": [("en", "Cymru Premier"), ("fr", "Championnat du pays de Galles de football")],
    "wales": [("en", "Cymru Premier"), ("fr", "Championnat du pays de Galles de football")],
    "cymru": [("en", "Cymru Premier"), ("fr", "Championnat du pays de Galles de football")],
    "australie": [("en", "A-League Men"), ("fr", "Championnat d'Australie de football")],
    "australia": [("en", "A-League Men"), ("fr", "Championnat d'Australie de football")],
    "a league": [("en", "A-League Men"), ("fr", "Championnat d'Australie de football")],
    "botola": [("fr", "Championnat du Maroc de football"), ("en", "Botola Pro")],
    "maroc": [("fr", "Championnat du Maroc de football"), ("en", "Botola Pro")],
    "algerie": [("fr", "Championnat d'Algérie de football"), ("en", "Algerian Ligue Professionnelle 1")],
    "tunisie": [("fr", "Championnat de Tunisie de football"), ("en", "Tunisian Ligue Professionnelle 1")],
    "egypte": [("fr", "Championnat d'Égypte de football"), ("en", "Egyptian Premier League")],
    "saudi": [("fr", "Championnat d'Arabie saoudite de football"), ("en", "Saudi Pro League")],
    "arabie": [("fr", "Championnat d'Arabie saoudite de football"), ("en", "Saudi Pro League")],
    "qatar": [("fr", "Championnat du Qatar de football"), ("en", "Qatar Stars League")],
    "emirats": [("fr", "Championnat des Émirats arabes unis de football"), ("en", "UAE Pro League")],
    "eau": [("fr", "Championnat des Émirats arabes unis de football"), ("en", "UAE Pro League")],
    "coree": [("fr", "Championnat de Corée du Sud de football"), ("en", "K League 1")],
    "colombie": [("fr", "Championnat de Colombie de football"), ("en", "Categoría Primera A")],
    "chili": [("fr", "Championnat du Chili de football"), ("en", "Chilean Primera División")],
}

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", "".join(c for c in s.lower().strip() if c.isalnum() or c == " ")).strip()

def _sim_score(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    stop = {"club", "sport", "sporting", "athletic", "united", "city", "real", "football"}
    toks_a = {w for w in na.split() if len(w) >= 4 and w not in stop}
    toks_b = {w for w in nb.split() if len(w) >= 4 and w not in stop}
    if toks_a and toks_b and (toks_a & toks_b):
        ratio = max(ratio, 0.72)
    return ratio

def _clean_cell(raw_html: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw_html)
    txt = html_lib.unescape(txt)
    txt = re.sub(r"\[[^\]]*\]", "", txt)
    return re.sub(r"\s+", " ", txt).strip()

def _search_wiki_titles(base_league: str, season_tok: str, lang: str = "fr") -> list[str]:
    ep = f"https://{lang}.wikipedia.org/w/api.php"
    must_words = [w for w in _norm(base_league).split() if len(w) >= 4]
    intitle_q = " ".join(f"intitle:{w}" for w in must_words[:3]) + f" {season_tok}"
    for sr_q in (intitle_q, f"{base_league} {season_tok}"):
        try:
            r = requests.get(
                ep,
                params={"action": "query", "list": "search", "srsearch": sr_q, "srlimit": 6, "format": "json"},
                headers=_HDRS,
                timeout=10,
            )
            if r.status_code == 200:
                hits = ((r.json() or {}).get("query") or {}).get("search") or []
                valid = []
                for h in hits:
                    t = str(h.get("title") or "")
                    tn = _norm(t)
                    if t and any(mw in tn for mw in must_words):
                        valid.append(t)
                if valid:
                    return valid
        except Exception:
            continue
    return []

def _fetch_wiki_html(title: str, lang: str = "fr") -> str:
    ep = f"https://{lang}.wikipedia.org/w/api.php"
    try:
        r = requests.get(
            ep,
            params={"action": "parse", "page": title, "prop": "text", "redirects": 1, "format": "json"},
            headers=_HDRS,
            timeout=12,
        )
        if r.status_code == 200:
            return str(((r.json() or {}).get("parse") or {}).get("text", {}).get("*", ""))
    except Exception:
        pass
    return ""

def _extract_matches_pure_python(html_str: str, season_year: int) -> list[dict]:
    if not html_str:
        return []
    score_re = re.compile(r"^(\d{1,2})\s*[-–—:]\s*(\d{1,2})$")
    rows = []

    for tbl_m in re.finditer(r"<table[^>]*>(.*?)</table>", html_str, re.S | re.I):
        tr_list = re.findall(r"<tr[^>]*>(.*?)</tr>", tbl_m.group(1), re.S | re.I)
        if len(tr_list) < 6:
            continue
        grid = []
        for tr in tr_list:
            cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)
            cleaned = [_clean_cell(c) for c in cells]
            if len(cleaned) >= 6:
                grid.append(cleaned)
        if len(grid) < 6:
            continue

        team_rows = []
        for row_cells in grid[1:]:
            t_col = 0
            while t_col < len(row_cells) and (not row_cells[t_col] or row_cells[t_col].isdigit()):
                t_col += 1
            if t_col >= len(row_cells) - 4:
                continue
            h_team = row_cells[t_col]
            if len(h_team) < 2 or h_team.lower().startswith(("domicile", "home", "équipe", "team", "club")):
                continue
            team_rows.append((t_col, h_team, row_cells))

        if len(team_rows) < 5:
            continue

        row_team_names = [h for _, h, _ in team_rows]
        temp_rows = []
        for r_idx, (t_col, h_team, row_cells) in enumerate(team_rows):
            score_cells = row_cells[t_col + 1:]
            for c_idx, cell_val in enumerate(score_cells):
                if r_idx == c_idx:
                    continue
                m = score_re.match(cell_val)
                if not m:
                    continue
                if c_idx < len(row_team_names):
                    a_team = row_team_names[c_idx]
                else:
                    hdr_idx = t_col + 1 + c_idx
                    a_team = grid[0][hdr_idx] if hdr_idx < len(grid[0]) else ""
                if not a_team or len(a_team) < 2 or a_team.isdigit():
                    continue
                hg, ag = int(m.group(1)), int(m.group(2))
                temp_rows.append({
                    "Date": f"{season_year}-01-{min(28, (len(temp_rows) % 28) + 1):02d}",
                    "HomeTeam": h_team,
                    "AwayTeam": a_team,
                    "FTHG": hg,
                    "FTAG": ag,
                    "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
                })
        if len(temp_rows) >= 10:
            rows.extend(temp_rows)

    return rows

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_wiki_league_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    clean_hint = re.sub(r"[^\w\s-]", " ", str(league_hint or "")).strip()
    low = _norm(f"{clean_hint} {home_team} {away_team}")
    queries = []
    for kw, q_list in _WIKI_QUERIES.items():
        matched = bool(re.search(rf"\b{re.escape(kw)}\b", low)) if len(kw) <= 4 else (kw in low)
        if matched:
            queries.extend(q_list)
    if not queries and clean_hint:
        queries.append(("fr", clean_hint))
        queries.append(("en", clean_hint))
    if not queries:
        return pd.DataFrame(), "aucune requête"

    all_rows, last_tried = [], ""
    seasons = [
        ("2026-2027", "2026–27", 2026),
        ("2025-2026", "2025–26", 2026),
        ("2026", "2026", 2026),
        ("2025", "2025", 2025),
        ("2024-2025", "2024–25", 2025),
    ]
    for sz_fr, sz_en, yr in seasons:
        for lang, bq in queries:
            sz_tok = sz_fr if lang == "fr" else sz_en
            titles = _search_wiki_titles(bq, sz_tok, lang=lang)
            for t in titles[:2]:
                last_tried = f"{lang}:{t}"
                html_str = _fetch_wiki_html(t, lang=lang)
                parsed = _extract_matches_pure_python(html_str, yr)
                if parsed:
                    all_rows.extend(parsed)
                    break
            if len(all_rows) >= 12:
                break
        if len(all_rows) >= 12:
            break

    if not all_rows:
        return pd.DataFrame(), last_tried or "page non trouvée"

    df = pd.DataFrame(all_rows).drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).reset_index(drop=True)
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams:
            best_t, best_sc = max(
                ((c, _sim_score(u_name, c)) for c in teams),
                key=lambda x: x[1],
                default=("", 0.0),
            )
            if best_t and best_sc >= 0.58:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

    df.attrs["source"] = f"Wikipedia ({last_tried})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, last_tried
