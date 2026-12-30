import difflib
import json
from pathlib import Path
import re
import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt
from csv_builder_bot import build_multi_source_csv

_ALIAS_CACHE_FILE = Path("team_alias_memory.json")
_RESERVE_RE = re.compile(r"\b(B|II|U21|U23)\b\s*$", re.I)
_GENERIC_CLUB_SUFFIXES = {
    "fc", "cf", "sc", "ac", "as", "us", "ss", "cd", "ud", "rc", "sd",
    "town", "city", "united", "utd", "university", "uni", "athletic",
    "rovers", "wanderers", "albion", "hotspur", "county", "borough",
    "olympique", "sporting", "real", "inter", "dynamo", "lokomotiv",
    "club", "calcio", "sport", "foot", "football", "met",
}

def _load_alias_mem() -> dict:
    try:
        if _ALIAS_CACHE_FILE.exists():
            return json.loads(_ALIAS_CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}

def _save_alias_mem(raw_name: str, resolved_name: str) -> None:
    if not raw_name or not resolved_name or raw_name.strip().lower() == resolved_name.strip().lower():
        return
    try:
        mem = _load_alias_mem()
        mem[raw_name.strip().lower()] = resolved_name.strip()
        _ALIAS_CACHE_FILE.write_text(json.dumps(mem, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

def _generate_team_variants(raw_name: str) -> list[str]:
    """Génère des variantes structurelles génériques en préservant les noms de clubs composés."""
    s = re.sub(r"\s+", " ", str(raw_name or "")).strip()
    if not s:
        return []

    variants = []
    mem = _load_alias_mem()
    if s.lower() in mem:
        variants.append(mem[s.lower()])

    variants.append(s)

    m_res = _RESERVE_RE.search(s)
    res_suffix = m_res.group(1).upper() if m_res else ""
    base = _RESERVE_RE.sub("", s).strip() if res_suffix else s
    tokens = base.split()

    # Pour un nom à 3+ mots (ex: "Cardiff Met University"), garder les 2 premiers mots ("Cardiff Met")
    if len(tokens) >= 3:
        prefix2 = " ".join(tokens[:2])
        variants.append(f"{prefix2} {res_suffix}".strip())

    # Si nom composé >= 2 mots :
    # Ne tronquer au 1er mot que si le 2e mot n'est PAS un suffixe officiel de club ("Town", "United", "City"...)
    # Ex: "Sporting Lisbonne B" -> "Sporting B", mais "Barry Town" reste "Barry Town" !
    if len(tokens) >= 2:
        second_is_club_suffix = tokens[1].lower() in _GENERIC_CLUB_SUFFIXES
        core = tokens[0] if (len(tokens[0]) >= 4 and not second_is_club_suffix) else " ".join(tokens[:2])
        if core.lower() not in _GENERIC_CLUB_SUFFIXES:
            if res_suffix:
                variants.append(f"{core} {res_suffix}")
                for tag in ("CP", "CF", "FC", "SC"):
                    variants.append(f"{core} {tag} {res_suffix}")
            else:
                variants.append(core)

        # Ne garder le dernier mot seul que s'il n'est PAS un suffixe générique
        last_tok = tokens[-1]
        if not res_suffix and len(last_tok) >= 5 and last_tok.lower() not in _GENERIC_CLUB_SUFFIXES:
            variants.append(last_tok)

    # Inversion standard des suffixes de réserve (B <-> II)
    if res_suffix == "B":
        variants.append(f"{base} II")
    elif res_suffix == "II":
        variants.append(f"{base} B")

    seen, out = set(), []
    for v in variants:
        k = v.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(v.strip())
    return out

def _align_team_in_df(raw_name: str, df_teams: list[str]) -> str:
    """Fait correspondre le nom demandé avec le libellé exact présent dans le DataFrame validé."""
    if not df_teams:
        return raw_name
    low_map = {t.lower(): t for t in df_teams}
    for cand in _generate_team_variants(raw_name):
        if cand.lower() in low_map:
            return low_map[cand.lower()]
    m_res = _RESERVE_RE.search(raw_name)
    pool = [t for t in df_teams if bool(_RESERVE_RE.search(t)) == bool(m_res)] or df_teams
    best = difflib.get_close_matches(raw_name, pool, n=1, cutoff=0.55)
    return best[0] if best else raw_name

def try_sportsdb_fallback(t1_raw: str, t2_raw: str, c_lbl: str, league_hint: str = "") -> bool:
    v1_list = _generate_team_variants(t1_raw)
    v2_list = _generate_team_variants(t2_raw)

    attempts = [(t1_raw, t2_raw, league_hint)]
    for cand1 in v1_list[:3]:
        for cand2 in v2_list[:3]:
            if league_hint:
                attempts.append((cand1, cand2, league_hint))
            attempts.append((cand1, cand2, ""))

    seen_att = set()
    last_diag = "Aucune source fiable (≥ 65/100)"

    for c1, c2, hint in attempts:
        sig = (c1.lower(), c2.lower(), hint.lower())
        if sig in seen_att:
            continue
        seen_att.add(sig)

        df_csv, lg_csv = build_multi_source_csv(c1, c2, league_hint=hint)
        q_score = int((df_csv.attrs or {}).get("quality_score", 0)) if isinstance(df_csv, pd.DataFrame) else 0

        if isinstance(df_csv, pd.DataFrame) and len(df_csv) >= 6 and q_score >= 65:
            df_teams = sorted(set(df_csv["HomeTeam"]).union(df_csv["AwayTeam"]))
            real_t1 = _align_team_in_df(t1_raw, df_teams)
            real_t2 = _align_team_in_df(t2_raw, df_teams)

            _save_alias_mem(t1_raw, real_t1)
            _save_alias_mem(t2_raw, real_t2)

            st.session_state["custom_df"] = df_csv
            st.session_state["_custom_df_label"] = str((df_csv.attrs or {}).get("source") or lg_csv or "CSV Officiel")
            st.session_state["a_lig"] = c_lbl
            st.session_state["a_eq1"] = real_t1
            st.session_state["a_eq2"] = real_t2
            st.session_state.pop("_sdb_last_diag", None)
            return True

        if lg_csv:
            last_diag = str(lg_csv)

    st.session_state["_sdb_last_diag"] = last_diag
    return False

def load_league_and_bot_ui(db: dict, fr: bool):
    cdf, c_lbl = st.session_state.get("custom_df"), ("📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)")
    opts = ([c_lbl] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 6 else []) + list(CHAMPIONNATS.keys())
    ligue = pick_opt("🏟️ Compétition" if fr else "🏟️ Competition", opts, "a_lig")
    if ligue.startswith("📂"):
        df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), "CUSTOM"
        lg_sub = str(st.session_state.get("_custom_df_label") or "CSV")
        safe_fn = re.sub(r"[^\w\-]+", "_", lg_sub).strip("_")[:48] or "ligue_officielle"
        st.caption(f"🌐 **{lg_sub}** • **{len(df)} matchs réels** chargés" if fr else f"🌐 **{lg_sub}** • **{len(df)} real matches** loaded")
        st.download_button("⬇️ Télécharger ce fichier .csv" if fr else "⬇️ Download this .csv file", data=df.to_csv(index=False).encode("utf-8"), file_name=f"{safe_fn}.csv", mime="text/csv", key="ana_dl_custom_csv", use_container_width=True)
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
        with st.spinner("Chargement..." if fr else "Loading..."):
            df, err = fetch_matches(fd)
        if df.empty:
            st.error(f"⚠️ Flux indisponible ({err})." if fr else f"⚠️ Feed unavailable ({err}).")
            return ligue, pd.DataFrame(), {}, "", c_lbl
        st.caption(f"✅ **{len(df)} matchs** • Calibration IA active" if fr else f"✅ **{len(df)} matches** • AI calibration active")

    with st.expander("🌐 Championnat hors liste ? (Collecteur Officiel)" if fr else "🌐 League not listed? (Official Collector)", expanded=False):
        b1, b2 = st.columns(2)
        e1 = b1.text_input("Équipe 1" if fr else "Team 1", placeholder="Melbourne Victory", key="ana_sdb_e1")
        e2 = b2.text_input("Équipe 2" if fr else "Team 2", placeholder="Auckland FC", key="ana_sdb_e2")
        lg_h = st.text_input("Pays ou championnat (recommandé)" if fr else "Country or league (recommended)", placeholder="Australie / A-League", key="ana_sdb_hint")
        if st.button("🔎 Construire le CSV officiel" if fr else "🔎 Build official CSV", key="ana_btn_sdb", disabled=(not e1 or not e2), use_container_width=True):
            with st.spinner("Vérification des sources officielles..." if fr else "Checking official sources..."):
                if try_sportsdb_fallback(e1.strip(), e2.strip(), c_lbl, league_hint=lg_h.strip()):
                    st.rerun()
                st.warning(f"⚠️ Collecte bloquée par l'audit qualité : {st.session_state.get('_sdb_last_diag', '')}")
    return ligue, df, v4c, code_fd, c_lbl
