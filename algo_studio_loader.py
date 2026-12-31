import json, os
from pathlib import Path
import pandas as pd
import streamlit as st
from csv_builder_bot import build_multi_source_csv

def list_local_datasets() -> list[tuple[str, str]]:
    found = []
    if Path(".cache_matches").is_dir():
        for fp in Path(".cache_matches").glob("*.json"):
            try:
                p = json.loads(fp.read_text(encoding="utf-8"))
                recs = p.get("records") or []
                if len(recs) >= 6:
                    found.append((f"🗄️ {p.get('label', fp.stem)} ({len(recs)}m)", str(fp), fp.stat().st_mtime))
            except Exception:
                pass
    for d in (".", "data", "csv", "exports", "cache"):
        if os.path.isdir(d):
            for fn in os.listdir(d):
                full = os.path.join(d, fn)
                if fn.lower().endswith(".csv") and os.path.isfile(full) and os.path.getsize(full) > 20:
                    found.append((f"📄 {fn if d == '.' else d + '/' + fn}", full, os.path.getmtime(full)))
    found.sort(key=lambda x: x[2], reverse=True)
    return [(l, p) for l, p, _ in found]

def load_dataset_df(path: str) -> pd.DataFrame:
    if path.lower().endswith(".json"):
        return pd.DataFrame(json.loads(Path(path).read_text(encoding="utf-8")).get("records") or [])
    return pd.read_csv(path, sep=None, engine="python")

def render_csv_and_bot_loader(disabled: bool, fr: bool, pick_fn, prefix: str = "st_custom_csv") -> bool:
    local_ds = list_local_datasets()
    if local_ds and not disabled:
        none_lbl = "— Aucun historique serveur —" if fr else "— No server dataset —"
        omap = dict(local_ds)
        sel = pick_fn("🗂️ Historiques serveur" if fr else "🗂️ Server datasets", [none_lbl] + list(omap), f"{prefix}_srv", disabled=disabled)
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
                    st.rerun()
                st.warning(f"Aucun historique trouvé ({lg_b})." if fr else f"No history found ({lg_b}).")

    cur_df, cur_nm = st.session_state.get(f"{prefix}_df"), st.session_state.get(f"{prefix}_name", "")
    if isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
        st.caption(f"✅ **{cur_nm}** prêt ({len(cur_df)} matchs)")
        return True
    return False
