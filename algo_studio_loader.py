import json, os
from pathlib import Path
import pandas as pd
import streamlit as st
from csv_builder_bot import build_multi_source_csv
from db_io import HTTP_SESS, SUPABASE_ID, SUPABASE_URL, sb_headers

@st.cache_data(ttl=120, show_spinner=False)
def _fetch_sb_cache_index() -> list[tuple[str, str, str]]:
    out = []
    try:
        url = f"{SUPABASE_URL}/rest/v1/{SUPABASE_ID}?user_id=like._cache_*&select=user_id,v4_meta"
        r = HTTP_SESS.get(url, headers=sb_headers(), timeout=8)
        if r.status_code == 200:
            for row in r.json() or []:
                meta = row.get("v4_meta") if isinstance(row, dict) else None
                if isinstance(meta, dict) and len(meta.get("records") or []) >= 6:
                    lbl = f"☁️ {meta.get('label', row.get('user_id'))} ({len(meta['records'])}m)"
                    out.append((lbl, f"sb:{row['user_id']}", str(meta.get("saved_at") or "")))
    except Exception:
        pass
    out.sort(key=lambda x: x[2], reverse=True)
    return [(l, p) for l, p, _ in out]

def list_local_datasets() -> list[tuple[str, str]]:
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
    for lbl, sb_ref in _fetch_sb_cache_index():
        raw_l = lbl.split(" ", 1)[-1].rsplit(" (", 1)[0]
        if raw_l not in seen_lbl:
            found.append((lbl, sb_ref))
    for d in (".", "data", "csv", "exports", "cache"):
        if os.path.isdir(d):
            for fn in os.listdir(d):
                full = os.path.join(d, fn)
                if fn.lower().endswith(".csv") and os.path.isfile(full) and os.path.getsize(full) > 20:
                    found.append((f"📄 {fn if d == '.' else d + '/' + fn}", full))
    return found

def load_dataset_df(path: str) -> pd.DataFrame:
    if path.startswith("sb:"):
        uid = path[3:]
        url = f"{SUPABASE_URL}/rest/v1/{SUPABASE_ID}?user_id=eq.{uid}&select=v4_meta"
        r = HTTP_SESS.get(url, headers=sb_headers(), timeout=8)
        if r.status_code == 200 and r.json():
            meta = (r.json()[0] or {}).get("v4_meta") or {}
            return pd.DataFrame(meta.get("records") or [])
        return pd.DataFrame()
    if path.lower().endswith(".json"):
        return pd.DataFrame(json.loads(Path(path).read_text(encoding="utf-8")).get("records") or [])
    return pd.read_csv(path, sep=None, engine="python")

def render_csv_and_bot_loader(disabled: bool, fr: bool, pick_fn, prefix: str = "st_custom_csv") -> bool:
    local_ds = list_local_datasets()
    if local_ds and not disabled:
        none_lbl = "— Aucun historique serveur —" if fr else "— No server dataset —"
        omap = dict(local_ds)
        sel = pick_fn("🗂️ Historiques serveur / Cloud" if fr else "🗂️ Server / Cloud datasets", [none_lbl] + list(omap), f"{prefix}_srv", disabled=disabled)
        if sel != none_lbl and st.session_state.get(f"{prefix}_loaded") != sel:
            try:
                df_s = load_dataset_df(omap[sel])
                if not df_s.empty:
                    st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_s, sel.split(" ", 1)[-1]
                    st.session_state[f"{prefix}_loaded"] = sel
                    st.rerun()
            except Exception as e:
                st.error(f"Erreur lecture : {e}")

    up = st.file_uploader("Importer (.csv)" if fr else "Upload (.csv)", type=["csv"], key=f"{prefix}_up", disabled=disabled)
    if up is not None:
        try:
            df_c = pd.read_csv(up, sep=None, engine="python")
            st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_c, up.name
            st.session_state.pop(f"{prefix}_loaded", None)
            return not df_c.empty
        except Exception as e:
            st.error(f"Erreur CSV : {e}"); return False

    if not disabled:
        c1, c2 = st.columns(2)
        t1 = c1.text_input("Équipe 1" if fr else "Team 1", placeholder="Al Ittihad Kalba", key=f"{prefix}_t1")
        t2 = c2.text_input("Équipe 2" if fr else "Team 2", placeholder="Bani Yas", key=f"{prefix}_t2")
        if st.button("🔎 Collecter (6 sources)" if fr else "🔎 Auto-fetch (6 sources)", key=f"{prefix}_btn", disabled=(not t1 and not t2), use_container_width=True):
            with st.spinner("Collecte en cours..." if fr else "Fetching..."):
                df_b, lg_b = build_multi_source_csv(t1 or t2, t2 or t1)
                if not df_b.empty:
                    st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_b, f"Bot_{lg_b}.csv"
                    st.session_state.pop(f"{prefix}_loaded", None)
                    _fetch_sb_cache_index.clear()
                    st.rerun()
                st.warning(f"Aucun historique trouvé ({lg_b})." if fr else f"No history found ({lg_b}).")

    cur_df, cur_nm = st.session_state.get(f"{prefix}_df"), st.session_state.get(f"{prefix}_name", "")
    if isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
        st.caption(f"✅ **{cur_nm}** prêt ({len(cur_df)} matchs)")
        return True
    return False
