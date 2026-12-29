import math
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Optional

_TEAM_ALIASES = {
    "psg": "paris saint germain",
    "paris sg": "paris saint germain",
    "om": "olympique marseille",
    "ol": "olympique lyonnais",
    "asse": "saint etienne",
    "st etienne": "saint etienne",
    "man utd": "manchester united",
    "man city": "manchester city",
    "spurs": "tottenham",
    "wolves": "wolverhampton",
    "inter": "inter milan",
    "ac milan": "milan",
    "atletico": "atletico madrid",
    "ath madrid": "atletico madrid",
    "ath bilbao": "athletic bilbao",
    "betis": "real betis",
    "sociedad": "real sociedad",
    "bayern": "bayern munich",
    "dortmund": "borussia dortmund",
    "leverkusen": "bayer leverkusen",
    "gladbach": "borussia monchengladbach",
    "sporting": "sporting cp",
    "benfica": "sl benfica",
    "porto": "fc porto",
}

_STOP_TOKENS = {
    "fc", "cf", "sc", "ac", "as", "aj", "rc", "ogc", "osc", "us", "ss", "cd",
    "ud", "rcd", "ca", "sv", "vfb", "vfl", "tsg", "fsv", "rb", "bsc", "sl",
    "sk", "fk", "nk", "gnk", "paok", "aek", "olympique", "sporting", "real",
    "club", "de", "la", "le", "les", "du", "des", "calcio", "united", "city",
}


def normalize_team_name(name: str) -> str:
    """Normalise un nom de club pour un appariement robuste entre ledger et CSV."""
    if not name:
        return ""
    txt = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    txt = re.sub(r"[^a-zA-Z0-9\s]", " ", txt.lower())
    txt = re.sub(r"\s+", " ", txt).strip()

    if txt in _TEAM_ALIASES:
        return _TEAM_ALIASES[txt]

    tokens = [t for t in txt.split() if t not in _STOP_TOKENS and len(t) > 1]
    cleaned = " ".join(tokens) if tokens else txt
    return _TEAM_ALIASES.get(cleaned, cleaned)


def _teams_match(team_a: str, team_b: str, threshold: float = 0.84) -> bool:
    """Vérifie si deux noms d'équipes désignent le même club."""
    na = normalize_team_name(team_a)
    nb = normalize_team_name(team_b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if len(na) >= 4 and len(nb) >= 4 and (na in nb or nb in na):
        return True
    return SequenceMatcher(None, na, nb).ratio() >= threshold


def _no_vig_probs(c1: float, cn: float, c2: float) -> Optional[tuple[float, float, float]]:
    """Convertit un triplet de cotes 1N2 en probabilités vraies (sans marge bookmaker)."""
    try:
        vals = [float(c1), float(cn), float(c2)]
        if any(not math.isfinite(x) or x <= 1.01 for x in vals):
            return None
        inv = [1.0 / x for x in vals]
        overround = sum(inv)
        if overround <= 0.0:
            return None
        return inv[0] / overround, inv[1] / overround, inv[2] / overround
    except (TypeError, ValueError):
        return None


def compute_clv(
    odds_taken: float,
    side: str,
    close_c1: float,
    close_cn: float,
    close_c2: float,
) -> dict:
    """
    Calcule la Closing Line Value (CLV) d'un pari validé.

    Paramètres :
      - odds_taken : cote capturée au moment de l'ajout au panier / ledger
      - side       : "1" (ou "H"), "N" (ou "D"), "2" (ou "A")
      - close_*    : cotes de clôture (ex. B365H/D/A récupérées après match)
    """
    side_map = {"1": 0, "H": 0, "N": 1, "D": 1, "2": 2, "A": 2}
    idx = side_map.get(str(side).strip().upper())
    if idx is None:
        return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}

    try:
        taken = float(odds_taken)
        if not math.isfinite(taken) or taken <= 1.01:
            return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}
    except (TypeError, ValueError):
        return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}

    probs = _no_vig_probs(close_c1, close_cn, close_c2)
    if probs is None:
        return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}

    p_close_fair = probs[idx]
    fair_close_odds = round(1.0 / max(1e-6, p_close_fair), 3)
    p_taken = 1.0 / taken

    clv_pct = round(((p_close_fair / p_taken) - 1.0) * 100.0, 2)
    return {
        "clv_pct": clv_pct,
        "fair_close_odds": fair_close_odds,
        "beat_close": clv_pct > 0.0,
    }


def enrich_ledger_with_clv(ledger_rows: list[dict], results_df) -> list[dict]:
    """
    Parcourt les entrées du _forward_ledger et renseigne la CLV dès que
    le match et ses cotes de clôture (B365H/D/A) apparaissent dans results_df.
    """
    if not ledger_rows or results_df is None or results_df.empty:
        return ledger_rows

    needed = {"HomeTeam", "AwayTeam", "B365H", "B365D", "B365A"}
    if not needed.issubset(results_df.columns):
        return ledger_rows

    # On garde les 250 derniers matchs du DataFrame pour un appariement rapide et récent
    recent_df = results_df.tail(250)
    exact_lookup: dict[tuple[str, str], tuple[float, float, float]] = {}
    records: list[tuple[str, str, float, float, float]] = []

    for _, r in recent_df.iterrows():
        h_raw = str(r["HomeTeam"]).strip()
        a_raw = str(r["AwayTeam"]).strip()
        odds_tuple = (r["B365H"], r["B365D"], r["B365A"])
        exact_lookup[(normalize_team_name(h_raw), normalize_team_name(a_raw))] = odds_tuple
        records.append((h_raw, a_raw, r["B365H"], r["B365D"], r["B365A"]))

    for entry in ledger_rows:
        if entry.get("clv_pct") is not None:
            continue

        h_entry = str(entry.get("home") or entry.get("HomeTeam") or "").strip()
        a_entry = str(entry.get("away") or entry.get("AwayTeam") or "").strip()
        if not h_entry or not a_entry:
            continue

        norm_key = (normalize_team_name(h_entry), normalize_team_name(a_entry))
        matched_odds = exact_lookup.get(norm_key)

        if matched_odds is None:
            for h_rec, a_rec, c1, cn, c2 in reversed(records):
                if _teams_match(h_entry, h_rec) and _teams_match(a_entry, a_rec):
                    matched_odds = (c1, cn, c2)
                    break

        if matched_odds is None:
            continue

        c1, cn, c2 = matched_odds
        res = compute_clv(
            odds_taken=entry.get("cote") or entry.get("Cote"),
            side=entry.get("pronostic") or entry.get("Pronostic"),
            close_c1=c1,
            close_cn=cn,
            close_c2=c2,
        )
        if res["clv_pct"] is not None:
            entry.update(res)

    return ledger_rows


def summarize_engine_clv(ledger_rows: list[dict]) -> dict[str, dict]:
    """Agrège la CLV moyenne et le taux de clôture battue par moteur IA."""
    stats: dict[str, list[float]] = {}
    for row in ledger_rows or []:
        clv = row.get("clv_pct")
        if clv is None:
            continue
        try:
            val = float(clv)
            if not math.isfinite(val):
                continue
        except (TypeError, ValueError):
            continue
        eng = str(row.get("moteur") or row.get("Moteur") or "Inconnu").strip()
        stats.setdefault(eng, []).append(val)

    summary = {}
    for eng, vals in stats.items():
        n = len(vals)
        beats = sum(1 for v in vals if v > 0.0)
        summary[eng] = {
            "count": n,
            "avg_clv_pct": round(sum(vals) / n, 2),
            "beat_rate_pct": round((beats / n) * 100.0, 1),
        }
    return summary


def format_clv_badge(engine_name: str, clv_summary: dict[str, dict]) -> str:
    """Retourne un badge texte prêt à afficher dans le podium ou l'encart moteur."""
    info = (clv_summary or {}).get(engine_name)
    if not info or info.get("count", 0) == 0:
        return "CLV —"
    avg = info["avg_clv_pct"]
    beat = info["beat_rate_pct"]
    sign = "+" if avg > 0 else ""
    return f"CLV {sign}{avg:.1f}% ({beat:.0f}% beat)"

