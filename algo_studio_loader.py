from datetime import datetime
import json, os
from pathlib import Path
import pandas as pd
import streamlit as st
from db_io import HTTP_SESS, SUPABASE_URL, sb_headers

_SB_TABLE = "smartstake_users"
_MIN_RECORDS = 20

def _fmt_ts(iso_or_epoch) -> str:
    try:
        dt = datetime.fromtimestamp(float(iso_or_epoch)) if isinstance(iso_or_epoch, (int, float)) else datetime.fromisoformat(str(iso_or_epoch))
        return dt.strftime("%d/%m %H:%M")
    except Exception:
        return ""

@st.cache_data(ttl=60, show_spinner=False)
def _fetch_sb_cache_index() -> tuple[list[tuple[str, str, str]], str]:
    out = []
    try:
        url = f"{SUPABASE_URL}/rest/v1/{_SB_TABLE}?user_id=like._cache_*&select=user_id,v4_meta"
        r = HTTP_SESS.get(url, headers=sb_headers(), timeout=8)
        if r.status_code != 200:
            return [], f"SB HTTP {r.status_code}"
        for row in r.json() or []:
            meta = row.get("v4_meta") if isinstance(row, dict) else None
            if isinstance(meta, dict) and len(meta.get("records") or []) >= _MIN_RECORDS:
                ts_s = _fmt_ts(meta.get("saved_at"))
                tag_ts = f" • {ts_s}" if ts_s else ""
                lbl = f"☁️ {meta.get('label', row.get('user_id'))} ({len(meta['records'])}m{tag_ts})"
                out.append((lbl, f"sb:{row['user_id']}", str(meta.get("saved_at") or "")))
    except Exception as e:
        return [], str(e)
    out.sort(key=lambda x: x[2], reverse=True)
    return [(l, p) for l, p, _ in out], ""

def list_local_datasets() -> tuple[list[tuple[str, str]], str]:
    found, seen_lbl = [], set()
    if Path(".cache_matches").is_dir():
        for fp in sorted(Path(".cache_matches").glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                p = json.loads(fp.read_text(encoding="utf-8"))
                recs = p.get("records") or []
                if len(recs) >= _MIN_RECORDS:
                    raw_l = str(p.get("label") or fp.stem)
                    seen_lbl.add(raw_l)
                    ts_s = _fmt_ts(p.get("saved_at") or fp.stat().st_mtime)
                    tag_ts = f" • {ts_s}" if ts_s else ""
                    found.append((f"🗄️ {raw_l} ({len(recs)}m{tag_ts})", str(fp)))
            except Exception:
                pass
    sb_items, sb_err = _fetch_sb_cache_index()
    for lbl, sb_ref in sb_items:
        raw_l = lbl.split(" ", 1)[-1].rsplit(" (", 1)[0]
        if raw_l not in seen_lbl:
            found.append((lbl, sb_ref))
    for d in (".", "data", "csv", "exports", "cache"):
        if os.path.isdir(d):
            for fn in os.listdir(d):
                full = os.path.join(d, fn)
                if fn.lower().endswith(".csv") and os.path.isfile(full) and os.path.getsize(full) > 20:
                    try:
                        with open(full, "r", encoding="utf-8", errors="ignore") as f_chk:
                            n_lines = sum(1 for _ in f_chk) - 1
                        if n_lines < _MIN_RECORDS:
                            continue
                    except Exception:
                        pass
                    found.append((f"📄 {fn if d == '.' else d + '/' + fn}", full))
    return found, sb_err

def load_dataset_df(path: str) -> pd.DataFrame:
    if not path:
        return pd.DataFrame()
    if path.startswith("sb:"):
        uid = path[3:]
        url = f"{SUPABASE_URL}/rest/v1/{_SB_TABLE}?user_id=eq.{uid}&select=v4_meta"
        r = HTTP_SESS.get(url, headers=sb_headers(), timeout=8)
        if r.status_code == 200 and r.json():
            meta = (r.json()[0] or {}).get("v4_meta") or {}
            return pd.DataFrame(meta.get("records") or [])
        return pd.DataFrame()
    if path.lower().endswith(".json"):
        return pd.DataFrame(json.loads(Path(path).read_text(encoding="utf-8")).get("records") or [])
    return pd.read_csv(path, sep=None, engine="python")

def render_csv_and_bot_loader(disabled: bool, fr: bool, pick_fn, prefix: str = "st_custom_csv", exclude_item: str = None) -> bool:
    raw_ds, sb_err = list_local_datasets()
    local_ds = [(l, p) for l, p in raw_ds if not exclude_item or (p != exclude_item and l.split(" ", 1)[-1] != exclude_item)]
    if not disabled:
        c_lbl, c_ref = st.columns([4, 1], vertical_alignment="center")
        last_w = st.session_state.get("_last_cache_sb_status", "")
        w_info = f" • Sync: {last_w}" if last_w and last_w != "OK" else ""
        c_lbl.caption(f"📚 **{len(local_ds)}** fichier(s) valides (≥{_MIN_RECORDS}m)" + (f" • ⚠️ {sb_err}" if sb_err else w_info))
        if c_ref.button("🔄", key=f"{prefix}_refresh", help="Actualiser la liste", use_container_width=True):
            _fetch_sb_cache_index.clear()
            st.rerun()

    if local_ds and not disabled:
        none_lbl = "— Choisir un historique généré —" if fr else "— Select a generated dataset —"
        omap = dict(local_ds)
        sel = pick_fn("🗂️ Historiques générés (Serveur / Cloud)" if fr else "🗂️ Generated datasets (Server / Cloud)", [none_lbl] + list(omap), f"{prefix}_srv", disabled=disabled)
        if sel != none_lbl and st.session_state.get(f"{prefix}_loaded") != sel:
            try:
                df_s = load_dataset_df(omap[sel])
                if not df_s.empty:
                    st.session_state[f"{prefix}_df"] = df_s
                    st.session_state[f"{prefix}_name"] = sel.split(" ", 1)[-1]
                    st.session_state[f"{prefix}_path"] = omap[sel]
                    st.session_state[f"{prefix}_loaded"] = sel
                    st.rerun()
            except Exception as e:
                st.error(f"Erreur lecture : {e}")

    up = st.file_uploader("Ou importer un fichier (.csv)" if fr else "Or upload a file (.csv)", type=["csv"], key=f"{prefix}_up", disabled=disabled)
    if up is not None:
        if exclude_item and up.name == exclude_item:
            st.warning("⚠️ Ce fichier est déjà utilisé en Échantillon A." if fr else "⚠️ File already used in Sample A.")
            return False
        try:
            df_c = pd.read_csv(up, sep=None, engine="python")
            if len(df_c) < _MIN_RECORDS:
                st.warning(f"⚠️ Fichier trop court ({len(df_c)} matchs, minimum {_MIN_RECORDS} requis)." if fr else f"⚠️ File too short ({len(df_c)} matches, minimum {_MIN_RECORDS} required).")
                return False
            st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_c, up.name
            st.session_state.pop(f"{prefix}_path", None)
            st.session_state.pop(f"{prefix}_loaded", None)
            return not df_c.empty
        except Exception as e:
            st.error(f"Erreur CSV : {e}"); return False

    cur_df, cur_nm = st.session_state.get(f"{prefix}_df"), st.session_state.get(f"{prefix}_name", "")
    if isinstance(cur_df, pd.DataFrame) and len(cur_df) >= _MIN_RECORDS:
        st.caption(f"✅ **{cur_nm}** sélectionné ({len(cur_df)} matchs)")
        return True
    elif isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
        st.session_state.pop(f"{prefix}_df", None)
        st.session_state.pop(f"{prefix}_name", None)
    return False
