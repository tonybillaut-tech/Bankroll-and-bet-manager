import difflib
import json
from pathlib import Path
import pandas as pd
from data_quality_guard import audit_match_df
from federation_parse import norm_txt

_CACHE_FILE = Path("learned_sources.json")

def load_learned(home: str, away: str) -> dict:
    key = "|".join(sorted([norm_txt(home), norm_txt(away)]))
    try:
        if _CACHE_FILE.exists():
            return json.loads(_CACHE_FILE.read_text(encoding="utf-8")).get(key, {})
    except Exception:
        pass
    return {}

def save_learned(home: str, away: str, payload: dict) -> None:
    key = "|".join(sorted([norm_txt(home), norm_txt(away)]))
    if not key:
        return
    try:
        data = json.loads(_CACHE_FILE.read_text(encoding="utf-8")) if _CACHE_FILE.exists() else {}
        data[key] = payload
        _CACHE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

def validate_candidate_df(df: pd.DataFrame, home: str, away: str, source: str, label: str) -> tuple[bool, pd.DataFrame]:
    if not isinstance(df, pd.DataFrame) or df.empty:
        return False, pd.DataFrame()
    clean = df.drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    teams = sorted(set(clean["HomeTeam"]).union(set(clean["AwayTeam"])))
    for u_name in (home, away):
        if u_name and u_name not in teams:
            best_t, best_sc = max(((c, difflib.SequenceMatcher(None, norm_txt(u_name), norm_txt(c)).ratio()) for c in teams), key=lambda x: x[1], default=("", 0.0))
            if best_t and best_sc >= 0.62:
                clean["HomeTeam"] = clean["HomeTeam"].replace(best_t, u_name)
                clean["AwayTeam"] = clean["AwayTeam"].replace(best_t, u_name)
    verdict = audit_match_df(clean, home_team=home, away_team=away, source_name=source)
    if verdict["valid"]:
        clean.attrs["source"] = f"{source} ({label}) — {verdict['summary']}"
        clean.attrs["last_date"] = str(clean["Date"].iloc[-1])
        clean.attrs["quality_score"] = verdict["score"]
        return True, clean
    return False, pd.DataFrame()
