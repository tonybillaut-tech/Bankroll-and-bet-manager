import pandas as pd
import streamlit as st
from post_match_calibrator import _CALIB_FILE, _load_calib_db, bootstrap_calibration_from_db, compute_engine_weights

HUMAN_LABELS = {"👤 Humain", "Humain", "human"}

def is_human_engine(name: str) -> bool:
    c = str(name or "").strip()
    return c in HUMAN_LABELS or "humain" in c.lower()

def render_calibration_commentary(cal_db: dict, fr: bool):
    glob = cal_db.get("GLOBAL") if isinstance(cal_db, dict) else None
    if not isinstance(glob, dict) or not glob:
        return
    summary = [{"eng": e, "n": int(s["n"]), "brier": float(s.get("sum_brier", 0.0)) / int(s["n"])} for e, s in glob.items() if not is_human_engine(e) and int(s.get("n", 0)) > 0]
    if not summary:
        return
    best = min(summary, key=lambda x: (x["brier"], -x["n"]))
    active = sum(1 for x in summary if x["n"] >= 12)
    top_n = max(summary, key=lambda x: x["n"])
    lines = [f"🏆 **Plus précis (GLOBAL)** : **{best['eng']}** (Brier **{best['brier']:.3f}** sur {best['n']} verdicts)." if fr else f"🏆 **Most accurate (GLOBAL)**: **{best['eng']}** (Brier **{best['brier']:.3f}** over {best['n']} verdicts)."]
    if active > 0:
        lines.append(f"🎯 **Auto-correction active** sur **{active} moteur(s)** (seuil ≥ 12 atteint)." if fr else f"🎯 **Auto-calibration active** on **{active} engine(s)**.")
    else:
        rem = max(1, 12 - top_n["n"])
        lines.append(f"🛡️ **Bouclier anti-surapprentissage** : encore **{rem} verdict(s)** sur **{top_n['eng']}** ({top_n['n']}/12)." if fr else f"🛡️ **Anti-overfitting guard**: **{rem} more verdict(s)** needed on **{top_n['eng']}** ({top_n['n']}/12).")
    st.info("\n\n".join(lines))

def render_human_benchmark(human_rows: list, algo_rows: list, fr: bool):
    if not human_rows:
        return
    st.markdown("##### 🧭 Benchmark : 👤 Humain vs Algorithmes" if fr else "##### 🧭 Benchmark: 👤 Human vs Algorithms")
    gh = next((r for r in human_rows if r["Ligue"] == "GLOBAL"), human_rows[0])
    ga = [r for r in algo_rows if r["Ligue"] == gh["Ligue"]]
    if ga:
        ba = min(ga, key=lambda x: x["Brier"])
        d = gh["Brier"] - ba["Brier"]
        c1, c2, c3 = st.columns(3)
        c1.metric(f"👤 Humain ({gh['Ligue']})", f"{gh['Brier']:.4f}", f"{gh['Verdicts']}v | Biais {gh['Biais']}", delta_color="off")
        c2.metric(f"🤖 Meilleur IA ({ba['Moteur']})", f"{ba['Brier']:.4f}", f"{d:+.4f} vs Humain", delta_color="inverse")
        c3.metric("Écart" if fr else "Edge", ("IA devant" if d > 0 else "Humain devant") if fr else ("AI ahead" if d > 0 else "Human ahead"), f"{abs(d):.4f} Brier", delta_color="off")
    if len(human_rows) > 1 or not ga:
        st.dataframe(pd.DataFrame(human_rows).sort_values(["Ligue", "Brier"]), use_container_width=True, hide_index=True)

def render_calibration_summary(db: dict, fr: bool):
    st.divider()
    st.markdown("#### 🎯 Calibration Post-Match (Brier Score & Biais)" if fr else "#### 🎯 Post-Match Calibration")
    cal_db = _load_calib_db()
    algo_rows, human_rows = [], []
    for lg, engines in cal_db.items():
        if not isinstance(engines, dict):
            continue
        ak = [e for e in engines if not is_human_engine(e)]
        w = compute_engine_weights(ak, lg) if ak else {}
        for eng, st_e in engines.items():
            n = int(st_e.get("n", 0))
            if n <= 0:
                continue
            brier, bias = round(float(st_e.get("sum_brier", 0.0)) / n, 4), f"{(float(st_e.get('sum_bias', 0.0)) / n) * 100:+.1f}%"
            if is_human_engine(eng):
                human_rows.append({"Ligue": lg, "Référence": eng, "Verdicts": n, "Brier": brier, "Biais": bias})
            else:
                algo_rows.append({"Ligue": lg, "Moteur": eng, "Verdicts": n, "Brier": brier, "Biais": bias, "Poids": f"{w.get(eng, 0.0) * 100:.0f}%"})
    if algo_rows:
        st.dataframe(pd.DataFrame(algo_rows).sort_values(["Ligue", "Brier"]), use_container_width=True, hide_index=True)
        render_calibration_commentary(cal_db, fr)
    elif not human_rows:
        st.info("Aucun verdict enregistré pour le moment." if fr else "No settled verdicts recorded yet.")
    render_human_benchmark(human_rows, algo_rows, fr)
    if st.button("🔄 Recalculer depuis Supabase" if fr else "🔄 Rebuild from Supabase", key="btn_rebuild_calib", use_container_width=True):
        if _CALIB_FILE.exists():
            _CALIB_FILE.unlink()
        nb = bootstrap_calibration_from_db(db)
        st.success(f"✅ {nb} verdicts analysés !")
        st.rerun()
