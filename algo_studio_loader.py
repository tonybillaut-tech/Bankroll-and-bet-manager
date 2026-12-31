import json, os
from pathlib import Path
import pandas as pd
import streamlit as st
from db_io import HTTP_SESS, SUPABASE_URL, sb_headers

_SB_TABLE = "smartstake_users"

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
            if isinstance(meta, dict) and len(meta.get("records") or []) >= 6:
                lbl = f"☁️ {meta.get('label', row.get('user_id'))} ({len(meta['records'])}m)"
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
                if len(recs) >= 6:
                    raw_l = str(p.get("label") or fp.stem)
                    seen_lbl.add(raw_l)
                    found.append((f"🗄️ {raw_l} ({len(recs)}m)", str(fp)))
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
                    found.append((f"📄 {fn if d == '.' else d + '/' + fn}", full))
    return found, sb_err

def load_dataset_df(path: str) -> pd.DataFrame:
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

def render_csv_and_bot_loader(disabled: bool, fr: bool, pick_fn, prefix: str = "st_custom_csv") -> bool:
    local_ds, sb_err = list_local_datasets()
    if not disabled:
        c_lbl, c_ref = st.columns([4, 1], vertical_alignment="center")
        c_lbl.caption(f"📚 **{len(local_ds)}** fichier(s) détecté(s)" + (f" • ⚠️ {sb_err}" if sb_err else ""))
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
                    st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_s, sel.split(" ", 1)[-1]
                    st.session_state[f"{prefix}_loaded"] = sel
                    st.rerun()
            except Exception as e:
                st.error(f"Erreur lecture : {e}")

    up = st.file_uploader("Ou importer un fichier (.csv)" if fr else "Or upload a file (.csv)", type=["csv"], key=f"{prefix}_up", disabled=disabled)
    if up is not None:
        try:
            df_c = pd.read_csv(up, sep=None, engine="python")
            st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_c, up.name
            st.session_state.pop(f"{prefix}_loaded", None)
            return not df_c.empty
        except Exception as e:
            st.error(f"Erreur CSV : {e}"); return False

    cur_df, cur_nm = st.session_state.get(f"{prefix}_df"), st.session_state.get(f"{prefix}_name", "")
    if isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
        st.caption(f"✅ **{cur_nm}** sélectionné ({len(cur_df)} matchs)")
        return True
    return False
