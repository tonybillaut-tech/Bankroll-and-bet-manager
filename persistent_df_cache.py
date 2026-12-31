from datetime import datetime
import hashlib, json
from pathlib import Path
import pandas as pd
from db_io import HTTP_SESS, SUPABASE_ID, SUPABASE_URL, sb_headers, upsert_row
from federation_parse import norm_txt

_CACHE_DIR = Path(".cache_matches")
_SB_PREFIX = "_cache_"

def _make_cache_key(home_team: str, away_team: str, league_hint: str = "") -> str:
    pair = "|".join(sorted([norm_txt(home_team), norm_txt(away_team)]))
    return hashlib.sha1(f"{pair}::{norm_txt(league_hint)}".encode("utf-8")).hexdigest()[:16]

def _payload_to_df(payload: dict, max_age_hours: float) -> tuple[pd.DataFrame, str]:
    saved_at = datetime.fromisoformat(str(payload.get("saved_at") or ""))
    age_h = (datetime.now() - saved_at).total_seconds() / 3600.0
    if age_h > max_age_hours:
        return pd.DataFrame(), ""
    recs = payload.get("records") or []
    if len(recs) < 6:
        return pd.DataFrame(), ""
    df = pd.DataFrame(recs)
    lbl = str(payload.get("label") or "Cache Certifié")
    tag = "🗄️ Cache Certifié" if age_h <= 12.0 else f"🗄️ Cache Secours ({int(age_h)}h)"
    df.attrs["source"] = f"{tag} • {payload.get('source', lbl)}"
    df.attrs["last_date"] = str(payload.get("last_date") or "")
    df.attrs["quality_score"] = int(payload.get("quality_score", 75))
    return df, lbl

def save_cached_df(df: pd.DataFrame, home_team: str, away_team: str, league_hint: str, label: str) -> None:
    if not isinstance(df, pd.DataFrame) or len(df) < 6:
        return
    q_score = int((df.attrs or {}).get("quality_score", 0))
    if q_score < 65:
        return
    key = _make_cache_key(home_team, away_team, league_hint)
    payload = {
        "saved_at": datetime.now().isoformat(),
        "label": label,
        "source": str((df.attrs or {}).get("source") or label),
        "last_date": str((df.attrs or {}).get("last_date") or ""),
        "quality_score": q_score,
        "records": df.to_dict(orient="records"),
    }
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (_CACHE_DIR / f"{key}.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    try:
        upsert_row({"user_id": f"{_SB_PREFIX}{key}", "v4_meta": payload})
    except Exception:
        pass

def load_cached_df(home_team: str, away_team: str, league_hint: str = "", max_age_hours: float = 12.0) -> tuple[pd.DataFrame, str]:
    key = _make_cache_key(home_team, away_team, league_hint)
    fp = _CACHE_DIR / f"{key}.json"
    if fp.exists():
        try:
            df, lbl = _payload_to_df(json.loads(fp.read_text(encoding="utf-8")), max_age_hours)
            if not df.empty:
                return df, lbl
        except Exception:
            pass
    try:
        url = f"{SUPABASE_URL}/rest/v1/{SUPABASE_ID}?user_id=eq.{_SB_PREFIX}{key}&select=v4_meta"
        r = HTTP_SESS.get(url, headers=sb_headers(), timeout=6)
        if r.status_code == 200 and r.json():
            payload = (r.json()[0] or {}).get("v4_meta")
            if isinstance(payload, dict):
                df, lbl = _payload_to_df(payload, max_age_hours)
                if not df.empty:
                    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    fp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                    return df, lbl
    except Exception:
        pass
    return pd.DataFrame(), ""

