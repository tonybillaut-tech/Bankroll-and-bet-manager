from datetime import datetime
import hashlib
import json
from pathlib import Path
import pandas as pd
from federation_parse import norm_txt

_CACHE_DIR = Path(".cache_matches")

def _make_cache_key(home_team: str, away_team: str, league_hint: str = "") -> str:
    pair = "|".join(sorted([norm_txt(home_team), norm_txt(away_team)]))
    raw = f"{pair}::{norm_txt(league_hint)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

def save_cached_df(df: pd.DataFrame, home_team: str, away_team: str, league_hint: str, label: str) -> None:
    if not isinstance(df, pd.DataFrame) or len(df) < 6:
        return
    q_score = int((df.attrs or {}).get("quality_score", 0))
    if q_score < 65:
        return
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        key = _make_cache_key(home_team, away_team, league_hint)
        payload = {
            "saved_at": datetime.now().isoformat(),
            "label": label,
            "source": str((df.attrs or {}).get("source") or label),
            "last_date": str((df.attrs or {}).get("last_date") or ""),
            "quality_score": q_score,
            "records": df.to_dict(orient="records"),
        }
        (_CACHE_DIR / f"{key}.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass

def load_cached_df(home_team: str, away_team: str, league_hint: str = "", max_age_hours: float = 12.0) -> tuple[pd.DataFrame, str]:
    try:
        key = _make_cache_key(home_team, away_team, league_hint)
        fp = _CACHE_DIR / f"{key}.json"
        if not fp.exists():
            return pd.DataFrame(), ""
        payload = json.loads(fp.read_text(encoding="utf-8"))
        saved_at = datetime.fromisoformat(str(payload.get("saved_at") or ""))
        age_hours = (datetime.now() - saved_at).total_seconds() / 3600.0
        if age_hours > max_age_hours:
            return pd.DataFrame(), ""

        records = payload.get("records") or []
        if len(records) < 6:
            return pd.DataFrame(), ""

        df = pd.DataFrame(records)
        q_score = int(payload.get("quality_score", 75))
        lbl = str(payload.get("label") or "Cache Certifié")
        tag = "🗄️ Cache Certifié" if age_hours <= 12.0 else f"🗄️ Cache Secours ({int(age_hours)}h)"
        df.attrs["source"] = f"{tag} • {payload.get('source', lbl)}"
        df.attrs["last_date"] = str(payload.get("last_date") or "")
        df.attrs["quality_score"] = q_score
        return df, lbl
    except Exception:
        return pd.DataFrame(), ""
