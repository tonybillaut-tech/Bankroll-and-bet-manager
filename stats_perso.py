import streamlit as st
import pandas as pd
from moteur import CHAMPIONNATS

_CODE_TO_LIGUE = {str(next(iter(v))): str(k) for k, v in CHAMPIONNATS.items() if v}

def _is_panier(p) -> bool:
    return isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier"))

def _source_kind(p: dict) -> str:
    srcs = p.get("Sources")
    if isinstance(srcs, list) and srcs:
        norm = {str(s).strip().lower() for s in srcs if str(s).strip()}
        if norm == {"humain"}: return "humain"
        if norm == {"ia"}: return "ia"
        return "mix"
    m = str(p.get("Moteur") or p.get("Algo") or "")
    if "Mix" in m: return "mix"
    if ("Humain" in m) or ("Manuel" in m): return "humain"
    return "ia"

def _is_human(p: dict) -> bool:
    return _source_kind(p) == "humain"

def _get_clv(p: dict):
    val = p.get("clv_percent")
    if val is None or val == "": return None
    try: return float(val)
    except (ValueError, TypeError): return None

def _render_chart(courbe: list, cap_dep: float, fr: bool):
    vals = [float(x) for x in courbe]
    try:
        import plotly.graph_objects as go
        color = "#10b981" if vals[-1] >= cap_dep else "#ef4444"
        fill = "rgba(16,185,129,0.16)" if vals[-1] >= cap_dep else "rgba(239,68,68,0.16)"
        fig = go.Figure()
        fig.add_hline(y=cap_dep, line_dash="dot", line_color="rgba(148,163,184,0.45)", line_width=1)
        fig.add_trace(go.Scatter(x=list(range(len(vals))), y=vals, mode="lines+markers", line=dict(color=color, width=2.4), marker=dict(size=4, color=color), fill="tozeroy", fillcolor=fill))
        fig.update_layout(height=190, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.55)", showlegend=False, dragmode=False, xaxis=dict(fixedrange=True, showgrid=False, tickfont=dict(color="#94a3b8", size=10)), yaxis=dict(fixedrange=True, gridcolor="rgba(148,163,184,0.12)", tickfont=dict(color="#94a3b8", size=10), ticksuffix=" €"))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "staticPlot": True})
    except Exception:
        col_cap = "Capital (€)" if fr else "Bankroll (€)"
        st.line_chart(pd.DataFrame({col_cap: vals}), use_container_width=True)

def _render_duel_10(paris_hu: list, paris_ia: list, fr: bool):
    done_h = [p for p in paris_hu if any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))][-10:]
    done_ia = [p for p in paris_ia if any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))][-10:]
    with st.container(border=True):
        st.markdown("### 🥊 Défi 10 Derniers Matchs : Homme vs Machine" if fr else "### 🥊 Last 10 Matches Challenge: Human vs Machine")
        if not done_h and not done_ia:
            st.info("Valide quelques paris **`👤 Humain`** et **`🤖 IA`** pour lancer le duel !" if fr else "Settle **`👤 Manual`** and **`🤖 AI`** bets to start the duel!")
            return
        def _calc_10(lst):
            pts = sum(1 for p in lst if "✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
            mis = sum(float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            prof = sum((float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) * (float(p.get("Cote", 1.0) or 1.0) - 1.0)) if ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))) else -float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            return pts, round(prof, 2), round((prof / mis * 100.0) if mis > 0 else 0.0, 1), len(lst)
        ph, prh, roih, nh = _calc_10(done_h)
        pia, pria, roiia, nia = _calc_10(done_ia)
        d1, d2 = st.columns(2)
        d1.metric(f"👤 {'Toi' if fr else 'You'} ({nh}/10)", f"{ph} pt(s)", f"{roih:+.1f}% ({prh:+.2f} €)")
        d2.metric(f"🤖 Machine ({nia}/10)", f"{pia} pt(s)", f"{roiia:+.1f}% ({pria:+.2f} €)")
        if nh == 0 or nia == 0: st.caption(f"⏳ Toi : {nh}/10 • IA : {nia}/10" if fr else f"⏳ You: {nh}/10 • AI: {nia}/10")
        elif (ph, roih) > (pia, roiia): st.success(f"🏆 **{'L\'Homme mène' if fr else 'Human leads'} ({ph} - {pia})**")
        elif (pia, roiia) > (ph, roih): st.warning(f"🤖 **{'La Machine mène' if fr else 'Machine leads'} ({pia} - {ph})**")
        else: st.info(f"🤝 **{'Égalité' if fr else 'Tie'} ({ph} - {pia})**")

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
            for dg, kg in ((par_ligue, lig), (par_moteur, mot)): dg[kg]["P"] += 1; dg[kg]["G"] += 1; dg[kg]["B"] += gp; dg[kg]["M"] += mise
        elif "❌" in st_p or "Perdu" in st_p:
            perdus += 1; mise_tot += mise; profit_net -= mise; cap_run -= mise
            courbe.append(round(cap_run, 2)); serie_cur = 0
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
    r4.metric("🔥 Série max" if fr else "🔥 Best Streak", f"{serie_max}", f"{encours} {'en cours' if fr else 'pending'}")

    if len(courbe) > 1: _render_chart(courbe, cap_dep, fr)

    def _build_table(data_dict: dict, label_col: str):
        rows = []
        if use_clv:
            for k, v in sorted(data_dict.items(), key=lambda x: (sum(x[1]["CLV"]) / len(x[1]["CLV"])) if x[1]["CLV"] else -999.0, reverse=True):
                n_clv = len(v["CLV"]); avg_c = (sum(v["CLV"]) / n_clv) if n_clv > 0 else None
                rows.append({label_col: k, ("Paris" if fr else "Bets"): n_clv if n_clv > 0 else v["P"], ("Clôture %" if fr else "CLV %"): f"{avg_c:+.2f}%" if avg_c is not None else "—", ("Battus" if fr else "Beat"): f"{(sum(1 for c in v['CLV'] if c > 0) / n_clv * 100.0):.0f}%" if n_clv > 0 else "—"})
        else:
            for k, v in sorted(data_dict.items(), key=lambda x: x[1]["B"], reverse=True):
                rows.append({label_col: k, ("Paris" if fr else "Bets"): v["P"], "%": f"{v['G'] / max(1, v['P']) * 100:.0f}%", ("Rend. %" if fr else "ROI %"): f"{(v['B'] / v['M'] * 100.0) if v['M'] > 0 else 0.0:+.1f}%", "€": round(v["B"], 2)})
        return pd.DataFrame(rows)

    if par_ligue: st.dataframe(_build_table(par_ligue, "Ligue" if fr else "League"), use_container_width=True, hide_index=True)
    if show_motors and par_moteur: st.dataframe(_build_table(par_moteur, "Moteur" if fr else "Engine"), use_container_width=True, hide_index=True)

def render_stats_perso(paris: list, cap_dep: float, fr: bool):
    if not paris:
        st.info("Aucun pari enregistré pour ton compte." if fr else "No bets recorded on your account yet."); return
    actifs = [p for p in paris if isinstance(p, dict) and not _is_panier(p)]
    paris_ia, paris_hu_all, paris_mix = [p for p in actifs if _source_kind(p) == "ia"], [p for p in actifs if _source_kind(p) == "humain"], [p for p in actifs if _source_kind(p) == "mix"]
    nb_hc = sum(1 for p in paris_hu_all if bool(p.get("HorsCadre")))
