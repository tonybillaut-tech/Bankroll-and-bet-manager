import streamlit as st
import pandas as pd
from forward_tracker import render_forward_scoreboard
from moteur import CHAMPIONNATS
from stats_charts import is_panier as _is_panier, source_kind as _source_kind, get_clv as _get_clv, render_bankroll_chart, render_duel_10
from stats_contrarian import is_contrarian, render_contrarian_section

_CODE_TO_LIGUE = {str(next(iter(v))): str(k) for k, v in CHAMPIONNATS.items() if v}

_TABLE_CSS = """
<style>
.ss-tbl-wrap { overflow-x: auto; margin: 8px 0 14px 0; border-radius: 10px; border: 1px solid rgba(148,163,184,0.18); background: rgba(15,23,42,0.45); }
.ss-tbl-wrap table { width: 100%; border-collapse: collapse; font-size: 13px; color: #e2e8f0; }
.ss-tbl-wrap th { background: rgba(30,41,59,0.85); color: #94a3b8; font-weight: 600; text-align: left; padding: 8px 10px; border-bottom: 1px solid rgba(148,163,184,0.2); white-space: nowrap; }
.ss-tbl-wrap td { padding: 7px 10px; border-bottom: 1px solid rgba(148,163,184,0.1); white-space: nowrap; }
.ss-tbl-wrap tr:last-child td { border-bottom: none; }
</style>
"""

def _is_human(p: dict) -> bool:
    return _source_kind(p) == "humain"

def _render_html_table(df: pd.DataFrame):
    html = df.to_html(index=False, border=0)
    st.markdown(f'<div class="ss-tbl-wrap">{html}</div>', unsafe_allow_html=True)

def _render_block(title: str, plist: list, cap_dep: float, show_motors: bool, fr: bool, key_prefix: str):
    c_title, c_switch = st.columns([3, 2])
    c_title.markdown(f"### {title}")
    opt_roi, opt_clv = ("📊 Rendement" if fr else "📊 ROI"), ("📈 Clôture" if fr else "📈 CLV")
    use_clv = (c_switch.radio("Indicateur" if fr else "Metric", [opt_roi, opt_clv], horizontal=True, label_visibility="collapsed", key=f"switch_{key_prefix}") == opt_clv)
    if not plist:
        st.caption("Aucun pari enregistré." if fr else "No bets recorded."); return

    gagnes = perdus = remb = encours = 0
    mise_tot = profit_net = best_g = 0.0
    cotes_g, serie_cur, serie_max = [], 0, 0
    courbe, cap_run = [cap_dep], cap_dep
    peak_cap, max_dd_pct = cap_dep, 0.0
    par_ligue, par_moteur, clv_all = {}, {}, []

    for p in plist:
        if not isinstance(p, dict) or _is_panier(p): continue
        st_p = str(p.get("Statut", ""))
        mise, cote, clv = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0), _get_clv(p)
        code = str(p.get("Code") or "Autre")
        lig = ("🏆 Coupe" if fr else "🏆 Cup") if code == "CUP" else (("🎫 Multi-compét." if fr else "🎫 Multi-comp.") if code == "MIX" else str(_CODE_TO_LIGUE.get(code, code)))
        mot = str(p.get("Moteur") or p.get("Algo") or ("🤖 IA" if fr else "🤖 AI"))
        if mot in ("—", "-", "None", "nan", ""): mot = "🤖 IA" if fr else "🤖 AI"
        for dg, kg in ((par_ligue, lig), (par_moteur, mot)):
            dg.setdefault(kg, {"P": 0, "G": 0, "B": 0.0, "M": 0.0, "CLV": []})
            if clv is not None: dg[kg]["CLV"].append(clv)
        if clv is not None: clv_all.append(clv)
        if "✅" in st_p or "Gagné" in st_p:
            gagnes += 1; gp = mise * (cote - 1.0); mise_tot += mise; profit_net += gp; cap_run += gp
            courbe.append(round(cap_run, 2)); cotes_g.append(cote); serie_cur += 1; serie_max = max(serie_max, serie_cur); best_g = max(best_g, gp)
            peak_cap = max(peak_cap, cap_run)
            for dg, kg in ((par_ligue, lig), (par_moteur, mot)): dg[kg]["P"] += 1; dg[kg]["G"] += 1; dg[kg]["B"] += gp; dg[kg]["M"] += mise
        elif "❌" in st_p or "Perdu" in st_p:
            perdus += 1; mise_tot += mise; profit_net -= mise; cap_run -= mise
            courbe.append(round(cap_run, 2)); serie_cur = 0
            if peak_cap > 0:
                max_dd_pct = max(max_dd_pct, ((peak_cap - cap_run) / peak_cap) * 100.0)
            for dg, kg in ((par_ligue, lig), (par_moteur, mot)): dg[kg]["P"] += 1; dg[kg]["B"] -= mise; dg[kg]["M"] += mise
        elif "🔄" in st_p or "Remboursé" in st_p: remb += 1
        else: encours += 1

    term = gagnes + perdus
    wr, roi = (gagnes / term * 100.0) if term > 0 else 0.0, (profit_net / mise_tot * 100.0) if mise_tot > 0 else 0.0
    cm = (sum(cotes_g) / len(cotes_g)) if cotes_g else 0.0
    clv_moy = (sum(clv_all) / len(clv_all)) if clv_all else None
    clv_beat = (sum(1 for x in clv_all if x > 0) / len(clv_all) * 100.0) if clv_all else 0.0

    r1, r2 = st.columns(2)
    r1.metric("🎯 Réussite" if fr else "🎯 Win Rate", f"{wr:.1f}%", f"{gagnes}{'G' if fr else 'W'}/{perdus}{'P' if fr else 'L'} ({remb})")
    r2.metric("📈 Écart clôture moy." if fr else "📈 Avg CLV", f"{clv_moy:+.2f}%" if clv_moy is not None else "—", f"{len(clv_all)} {'mesurés' if fr else 'tracked'} ({clv_beat:.0f}% > 0)" if clv_all else ("En attente de clôture" if fr else "Pending closing")) if use_clv else r2.metric("📊 Rendement" if fr else "📊 ROI", f"{roi:+.1f}%", f"{profit_net:+.2f} €")
    r3, r4 = st.columns(2)
    r3.metric("💎 Cote moy." if fr else "💎 Avg Odds", f"{cm:.2f}" if cm > 0 else "—", f"Max +{best_g:.2f} €")
    r4.metric("🔥 Série / DD max" if fr else "🔥 Streak / Max DD", f"{serie_max} / -{max_dd_pct:.1f}%", f"{encours} {'en cours' if fr else 'pending'}")

    if len(courbe) > 1: render_bankroll_chart(courbe, cap_dep, fr)

    def _build_table(data_dict: dict, label_col: str):
        rows = []
        if use_clv:
            for k, v in sorted(data_dict.items(), key=lambda x: (len(x[1]["CLV"]) > 0, (sum(x[1]["CLV"]) / len(x[1]["CLV"])) if x[1]["CLV"] else -999.0), reverse=True):
                n_clv = len(v["CLV"]); avg_c = (sum(v["CLV"]) / n_clv) if n_clv > 0 else None
                rows.append({label_col: k, ("Paris" if fr else "Bets"): n_clv if n_clv > 0 else v["P"], ("Clôture %" if fr else "CLV %"): f"{avg_c:+.2f}%" if avg_c is not None else "—", ("Battus" if fr else "Beat"): f"{(sum(1 for c in v['CLV'] if c > 0) / n_clv * 100.0):.0f}%" if n_clv > 0 else "—"})
        else:
            for k, v in sorted(data_dict.items(), key=lambda x: (x[1]["P"] > 0, x[1]["B"]), reverse=True):
                rows.append({label_col: k, ("Paris" if fr else "Bets"): v["P"], "%": f"{v['G'] / max(1, v['P']) * 100:.0f}%", ("Rend. %" if fr else "ROI %"): f"{(v['B'] / v['M'] * 100.0) if v['M'] > 0 else 0.0:+.1f}%", "€": f"{v['B']:+.2f}"})
        return pd.DataFrame(rows)

    if par_ligue: _render_html_table(_build_table(par_ligue, "Ligue" if fr else "League"))
    if show_motors and par_moteur: _render_html_table(_build_table(par_moteur, "Moteur" if fr else "Engine"))

def render_stats_perso(paris: list, cap_dep: float, fr: bool):
    st.markdown(_TABLE_CSS, unsafe_allow_html=True)
    if not paris:
        try:
            render_forward_scoreboard(fr=fr)
        except Exception:
            pass
        st.info("Aucun pari enregistré pour ton compte." if fr else "No bets recorded on your account yet."); return

    actifs = [p for p in paris if isinstance(p, dict) and not _is_panier(p)]
    paris_ia, paris_hu_all, paris_mix = [p for p in actifs if _source_kind(p) == "ia"], [p for p in actifs if _source_kind(p) == "humain"], [p for p in actifs if _source_kind(p) == "mix"]
    nb_hc = sum(1 for p in paris_hu_all if bool(p.get("HorsCadre")))
    inc_hc = st.toggle(f"Inclure les paris humains hors cadre ({nb_hc})" if fr else f"Include out-of-framework manual bets ({nb_hc})", value=False, key="stats_inc_hc") if nb_hc > 0 else False
    paris_hu = paris_hu_all if inc_hc else [p for p in paris_hu_all if not bool(p.get("HorsCadre"))]

    render_duel_10(paris_hu, paris_ia, fr)
    st.divider()

    sec_ia = f"🤖 IA ({len(paris_ia)})"
    sec_co = f"⚡ Contrarian ({sum(1 for p in paris_ia if is_contrarian(p))})"
    sec_hu = f"👤 Humain ({len(paris_hu)})" if fr else f"👤 Manual ({len(paris_hu)})"
    sec_fwd = "🔬 Forward"
    sec_opts = [sec_ia, sec_co, sec_hu]
    if paris_mix:
        sec_mix = f"🎫 Mix ({len(paris_mix)})"
        sec_opts.append(sec_mix)
    else:
        sec_mix = ""
    sec_opts.append(sec_fwd)

    chosen = st.radio("Section Stats", sec_opts, horizontal=True, label_visibility="collapsed", key="stats_perso_section")

    if chosen == sec_ia:
        _render_block("🤖 Performance des Algorithmes IA" if fr else "🤖 AI Algorithms Performance", paris_ia, cap_dep, show_motors=True, fr=fr, key_prefix="ia")
    elif chosen == sec_co:
        render_contrarian_section(paris_ia, cap_dep, _render_block, fr)
    elif chosen == sec_hu:
        _render_block("👤 Performance des Paris Humains" if fr else "👤 Manual Bets Performance", paris_hu, cap_dep, show_motors=False, fr=fr, key_prefix="hu")
    elif sec_mix and chosen == sec_mix:
        _render_block("🎫 Combinés Mixtes (IA + Humain)" if fr else "🎫 Mixed Accumulators (AI + Manual)", paris_mix, cap_dep, show_motors=False, fr=fr, key_prefix="mix")
    else:
        try:
            render_forward_scoreboard(fr=fr)
        except Exception as e:
            st.error(f"Erreur Forward-Test : {e}")
