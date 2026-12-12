import io
import time
import threading
import streamlit as st
import pandas as pd
from moteur import CHAMPIONNATS
from bt_core import fetch_odds_df
from genesis import run_ab_benchmark
from database import load_db, save_db

def _is_admin_user() -> bool:
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip().lower() == "frexitony":
            return True
    for val in st.session_state.values():
        if isinstance(val, str) and val.strip().lower() == "frexitony":
            return True
    return False

def _compute_universal_profile(champions_map: dict):
    valid = [info for info in champions_map.values() if isinstance(info.get("genes"), (list, tuple)) and len(info["genes"]) == 11]
    if not valid:
        return None
    min_f = min(float(x.get("fit", 0.0)) for x in valid)
    weights = [max(0.05, float(x.get("fit", 0.0)) - min_f + 0.10) for x in valid]
    tot_w = sum(weights)
    univ_genes = [round(sum(w * float(info["genes"][i]) for w, info in zip(weights, valid)) / tot_w, 4) for i in range(11)]
    avg_fit = round(sum(float(x.get("fit", 0.0)) for x in valid) / len(valid), 4)
    avg_roi = round(sum(float(x.get("roi", 0.0)) for x in valid) / len(valid), 1)
    return {"genes": univ_genes, "fit": avg_fit, "roi": avg_roi, "n_ligues": len(valid)}

def _draw_static_chart(df_plot: pd.DataFrame, ylabel: str = ""):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(6.5, 2.9), dpi=150)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#0f172a")
        colors = ["#60a5fa", "#34d399"]
        x_pos = range(len(df_plot))

        for idx, col in enumerate(df_plot.columns):
            ax.plot(x_pos, df_plot[col].values, label=col, linewidth=2.2, color=colors[idx % len(colors)])

        ax.tick_params(colors="#cbd5e1", labelsize=8)
        if df_plot.index.dtype == "object" and len(df_plot) > 10:
            clean_lbls = []
            for lbl in df_plot.index:
                val = CHAMPIONNATS.get(lbl, str(lbl).split(" ", 1)[-1])
                code = next(iter(val)) if isinstance(val, (dict, list, tuple, set)) else str(val)
                clean_lbls.append(code[:8])
            step = max(1, len(clean_lbls) // 10)
            ticks = list(range(0, len(clean_lbls), step))
            ax.set_xticks(ticks)
            ax.set_xticklabels([clean_lbls[i] for i in ticks], rotation=35, ha="right", fontsize=7.5)
        else:
            step = max(1, len(df_plot) // 10)
            ticks = list(range(0, len(df_plot), step))
            ax.set_xticks(ticks)
            ax.set_xticklabels([str(df_plot.index[i]) for i in ticks], fontsize=7.5)

        ax.grid(True, linestyle="--", alpha=0.25, color="#475569")
        for spine in ax.spines.values():
            spine.set_visible(False)
        if ylabel:
            ax.set_ylabel(ylabel, color="#cbd5e1", fontsize=8)
        leg = ax.legend(frameon=False, fontsize=8, loc="upper left")
        for txt in leg.get_texts():
            txt.set_color("#f8fafc")
        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, facecolor="#0f172a")
        plt.close(fig)
        buf.seek(0)
        st.image(buf, use_container_width=True)
    except Exception as err:
        st.caption(f"(Fallback graphique : {err})")
        st.line_chart(df_plot)

def _save_champions_to_supabase(champions_map: dict, univ_profile: dict = None):
    fresh_db = load_db()
    meta = dict(fresh_db.get("_v4_meta", {}))
    migrants = [list(m) for m in meta.get("_v9_migrants", []) if isinstance(m, (list, tuple)) and len(m) == 11]

    ranked = sorted(champions_map.items(), key=lambda x: x[1]["fit"], reverse=True)
    for lig_name, info in ranked:
        if str(lig_name).startswith("📂"):
            meta_key = "CUSTOM_CSV"
        else:
            fd_val = CHAMPIONNATS.get(lig_name, lig_name)
            meta_key = next(iter(fd_val)) if isinstance(fd_val, (dict, list, tuple, set)) else str(fd_val)
        entry = dict(meta.get(meta_key, {}))
        entry["genesis_genes"] = [round(float(x), 4) for x in info["genes"]]
        entry["genesis_algo"] = info.get("algo", "ab_test")
        entry["genesis_fit"] = round(float(info.get("fit", 0.0)), 4)
        if "roi" in info:
            entry["genesis_roi"] = round(float(info["roi"]), 1)
        if "paris" in info:
            entry["genesis_paris"] = int(info["paris"])
        meta[meta_key] = entry

    if isinstance(univ_profile, dict) and len(univ_profile.get("genes", [])) == 11:
        u_genes = [round(float(x), 4) for x in univ_profile["genes"]]
        for u_key in ("GLOBAL_UNIVERSAL", "CUSTOM_CSV"):
            u_entry = dict(meta.get(u_key, {}))
            u_entry["genesis_genes"] = u_genes
            u_entry["genesis_algo"] = "Global_38"
            u_entry["genesis_fit"] = float(univ_profile.get("fit", 0.0))
            u_entry["genesis_roi"] = float(univ_profile.get("roi", 0.0))
            meta[u_key] = u_entry

    top_new = [[round(float(x), 4) for x in info["genes"]] for _, info in ranked[:6]]
    merged = top_new + [m for m in migrants if m not in top_new]
    meta["_v9_migrants"] = merged[:8]

    save_db({"_v4_meta": meta})
    st.cache_data.clear()
    return len(ranked), len(meta["_v9_migrants"])

def _run_bench_bg_worker(job: dict, mode_scope: str, lig: str, cdf, n_pop: int, n_gen: int, meta: dict):
    try:
        migrants = meta.get("_v9_migrants", [])
        if mode_scope == "single":
            job["pct"] = 5
            job["txt"] = f"⏳ Chargement des cotes ({lig})..."
            is_c = lig.startswith("📂")
            df_target = cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS[lig])
            if job.get("stop"):
                job["status"] = "stopped"
                return
            fd_val = CHAMPIONNATS.get(lig, lig)
            meta_key = "CUSTOM_CSV" if is_c else (next(iter(fd_val)) if isinstance(fd_val, (dict, list, tuple, set)) else str(fd_val))
            seed_g = meta.get(meta_key, meta.get("GLOBAL_UNIVERSAL", {})).get("genesis_genes")

            def _cb(algo_name, g, tot):
                if job.get("stop"):
                    raise InterruptedError("stopped")
                base = 10 if "V9.0" in algo_name else 55
                job["pct"] = min(98, base + int((g / max(1, tot)) * 42))
                job["txt"] = f"⏳ {algo_name} • Génération {g}/{tot} ({lig})..."

            res = run_ab_benchmark(df_target, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen, progress_cb=_cb)
            job["result"] = {"scope": "single", "lig": lig, "res": res}
        else:
            ligues_list = list(CHAMPIONNATS.items())
            tot_l = len(ligues_list)
            rows, sum_fit_c, sum_fit_a, sum_roi_c, sum_roi_a = [], [], [], [], []
            champions = {}
            wins_a = wins_c = 0

            for idx, (l_name, l_code) in enumerate(ligues_list, 1):
                if job.get("stop"):
                    job["status"] = "stopped"
                    return
                job["pct"] = max(2, int(((idx - 1) / tot_l) * 96))
                job["txt"] = f"⏳ [{idx}/{tot_l}] Benchmark {l_name}..."
                df_l = fetch_odds_df(l_code)
                if len(df_l) < 65:
                    continue
                fd_key = next(iter(l_code)) if isinstance(l_code, (dict, list, tuple, set)) else str(l_code)
                seed_g = meta.get(fd_key, meta.get(l_name, {})).get("genesis_genes")
                res = run_ab_benchmark(df_l, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen)
                c_d, a_d = res["Classic (V9.0)"], res["Adaptive (V9.1)"]
                a_wins = a_d["Fitness"] >= c_d["Fitness"]
                wins_a += int(a_wins)
                wins_c += int(not a_wins)
                sum_fit_c.append(c_d["Fitness"])
                sum_fit_a.append(a_d["Fitness"])
                sum_roi_c.append(c_d["ROI (%)"])
                sum_roi_a.append(a_d["ROI (%)"])
                win_obj = a_d if a_wins else c_d
                champions[l_name] = {
                    "genes": win_obj["Genes"],
                    "fit": win_obj["Fitness"],
                    "roi": win_obj["ROI (%)"],
                    "paris": win_obj["Paris"],
                    "algo": "V9.1" if a_wins else "V9.0",
                }
                rows.append({
                    "Ligue": l_name,
                    "Fit V9.0": c_d["Fitness"],
                    "Fit V9.1": a_d["Fitness"],
                    "Δ Fit": round(a_d["Fitness"] - c_d["Fitness"], 4),
                    "ROI V9.0 (%)": c_d["ROI (%)"],
                    "ROI V9.1 (%)": a_d["ROI (%)"],
                    "Δ ROI": round(a_d["ROI (%)"] - c_d["ROI (%)"], 1),
                    "Gagnant": "V9.1" if a_wins else "V9.0",
                })

            univ_profile = _compute_universal_profile(champions)
            job["result"] = {
                "scope": "all",
                "rows": rows,
                "champions": champions,
                "universal": univ_profile,
                "wins_a": wins_a,
                "wins_c": wins_c,
                "avg_fit_c": round(sum(sum_fit_c) / max(1, len(sum_fit_c)), 4),
                "avg_fit_a": round(sum(sum_fit_a) / max(1, len(sum_fit_a)), 4),
                "avg_roi_c": round(sum(sum_roi_c) / max(1, len(sum_roi_c)), 1),
                "avg_roi_a": round(sum(sum_roi_a) / max(1, len(sum_roi_a)), 1),
            }

        job["pct"] = 100
        job["txt"] = "✅ Terminé !"
        job["status"] = "done"
    except InterruptedError:
        job["status"] = "stopped"
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)

@st.fragment(run_every=2.0)
def _poll_running_progress(jobs: dict):
    job = jobs.get("genesis_ab_bench")
    if isinstance(job, dict) and job.get("status") == "running":
        st.progress(int(job.get("pct", 5)), text=job.get("txt", "⏳ En cours..."))
    else:
        st.rerun()

def _render_bench_results(fr: bool, job: dict):
    if job.get("status") == "stopped":
        st.warning("🛑 Simulation arrêtée." if fr else "🛑 Simulation stopped.")
        return
    if job.get("status") == "error":
        st.error(f"⚠️ Erreur benchmark : {job.get('error')}")
        return
    if job.get("status") != "done" or "result" not in job:
        return

    is_admin = _is_admin_user()
    data = job["result"]
    if data.get("scope") == "single":
        res = data["res"]
        c_data, a_data = res["Classic (V9.0)"], res["Adaptive (V9.1)"]
        diff_fit = round(a_data["Fitness"] - c_data["Fitness"], 4)
        diff_roi = round(a_data["ROI (%)"] - c_data["ROI (%)"], 1)
        a_wins = diff_fit >= 0
        win_obj = a_data if a_wins else c_data
        winner = "V9.1 Adaptive" if a_wins else "V9.0 Classic"

        with st.container(border=True):
            st.markdown(f"**🏆 {'Verdict' if fr else 'Winner'} ({data['lig']}) : {winner}** (`{diff_fit:+.4f}` Fitness • `{diff_roi:+.1f}%` ROI)")
            if is_admin:
                if st.button("💾 Sauvegarder ce champion (Base Globale Admin)" if fr else "💾 Save Champion (Global Admin DB)", key="save_single_champ", use_container_width=True):
                    payload = {
                        data["lig"]: {
                            "genes": win_obj["Genes"],
                            "fit": win_obj["Fitness"],
                            "roi": win_obj["ROI (%)"],
                            "paris": win_obj["Paris"],
                            "algo": winner,
                        }
                    }
                    n_saved, n_mig = _save_champions_to_supabase(payload)
                    st.success(f"✅ Champion enregistré dans la base globale ({n_mig} migrants actifs)." if fr else f"✅ Saved champion to global DB ({n_mig} active migrants).")
            else:
                if st.button("📌 Appliquer ce champion à ma session" if fr else "📌 Apply Champion to My Session", key="save_local_champ", use_container_width=True):
                    st.session_state.setdefault("_local_genesis_champions", {})[data["lig"]] = list(win_obj["Genes"])
                    st.success("✅ Champion actif pour votre session en cours (la base globale reste protégée)." if fr else "✅ Champion active for your current session (global DB protected).")

            df_comp = pd.DataFrame({
                "Fitness": [c_data["Fitness"], a_data["Fitness"]],
                "ROI (%)": [c_data["ROI (%)"], a_data["ROI (%)"]],
                "Paris" if fr else "Bets": [c_data["Paris"], a_data["Paris"]],
            }, index=["Classic (V9.0)", "Adaptive (V9.1)"])
            st.dataframe(df_comp, use_container_width=True)

            if c_data.get("hist_fit") and a_data.get("hist_fit"):
                st.caption("📈 Fitness par génération" if fr else "📈 Fitness per Generation")
                df_cf = pd.DataFrame({"Classic (V9.0)": c_data["hist_fit"], "Adaptive (V9.1)": a_data["hist_fit"]})
                df_cf.index = range(1, len(df_cf) + 1)
                _draw_static_chart(df_cf, "Fitness")

                st.caption("💰 ROI (%) par génération" if fr else "💰 ROI (%) per Generation")
                df_cr = pd.DataFrame({"Classic (V9.0)": c_data["hist_roi"], "Adaptive (V9.1)": a_data["hist_roi"]})
                df_cr.index = range(1, len(df_cr) + 1)
                _draw_static_chart(df_cr, "ROI (%)")

            with st.expander("🧬 Voir les 11 gènes optimisés" if fr else "🧬 View 11 optimized genes"):
                st.write("**Classic (V9.0) :**", c_data["Genes"])
                st.write("**Adaptive (V9.1) :**", a_data["Genes"])
    else:
        rows = data.get("rows", [])
        champs = data.get("champions", {})
        univ = data.get("universal")
        with st.container(border=True):
            tot_tested = data["wins_a"] + data["wins_c"]
            winner_glob = "V9.1 Adaptive" if data["avg_fit_a"] >= data["avg_fit_c"] else "V9.0 Classic"
            st.markdown(f"**🌍 {'Verdict Global' if fr else 'Global Verdict'} ({tot_tested} ligues) : {winner_glob}**")

            if is_admin:
                if champs and st.button(f"💾 Sauvegarder les {len(champs)} champions + profil Universel (Admin)" if fr else f"💾 Save {len(champs)} Champions + Universal (Admin)", type="primary", key="save_all_champs", use_container_width=True):
                    n_saved, n_mig = _save_champions_to_supabase(champs, univ)
                    st.success(f"✅ {n_saved} champions + profil Universel enregistrés ({n_mig} migrants actifs) !" if fr else f"✅ {n_saved} champions + Universal profile saved ({n_mig} active migrants)!")
            else:
                st.info("🔒 Mode consultation : la sauvegarde sur la base globale est réservée à l'administrateur." if fr else "🔒 Read-only mode: saving to the global database is restricted to the administrator.")

            df_glob = pd.DataFrame({
                "Ligues gagnées" if fr else "Leagues Won": [data["wins_c"], data["wins_a"]],
                "Fitness Moyenne" if fr else "Avg Fitness": [data["avg_fit_c"], data["avg_fit_a"]],
                "ROI Moyen (%)" if fr else "Avg ROI (%)": [data["avg_roi_c"], data["avg_roi_a"]],
            }, index=["Classic (V9.0)", "Adaptive (V9.1)"])
            st.dataframe(df_glob, use_container_width=True)

            if isinstance(univ, dict):
                with st.expander("🌐 38e Profil : Génome Global / Universel (CSV & nouvelles ligues)" if fr else "🌐 38th Profile: Global / Universal Genome (CSV & new leagues)"):
                    st.caption(f"Synthèse pondérée sur {univ['n_ligues']} ligues • Fitness moy: `{univ['fit']}` • ROI moy: `{univ['roi']}%`")
                    st.write(univ["genes"])

            if rows:
                df_all = pd.DataFrame(rows)
                _draw_static_chart(df_all.set_index("Ligue")[["ROI V9.0 (%)", "ROI V9.1 (%)"]], "ROI (%)")
                st.dataframe(df_all, use_container_width=True, hide_index=True)

def render_benchmark(db: dict, cdf, has_c: bool, fr: bool, jobs: dict):
    job = jobs.get("genesis_ab_bench")
    is_running = isinstance(job, dict) and job.get("status") == "running"

    with st.container(border=True):
        st.markdown(f"**{'🧬 Comparatif Genesis : V9.0 Classic vs V9.1 Adaptive' if fr else '🧬 Genesis Benchmark: V9.0 Classic vs V9.1 Adaptive'}**")
        with st.expander("ℹ️ Comment lire ce comparatif ?" if fr else "ℹ️ How to read this benchmark?"):
            st.markdown(
                "- **Fitness** : note globale combinant la précision des probabilités et la rentabilité. Plus elle est élevée, plus l'IA est fiable sur ce championnat.\n"
                "- **ROI (%)** : rendement historique simulé sur les paris détectés.\n"
                "- **V9.0 vs V9.1** : chaque championnat possède ses propres caractéristiques ; l'application sélectionne automatiquement le vainqueur."
                if fr else
                "- **Fitness**: combined score of probability accuracy and profitability. Higher means more reliable on this league.\n"
                "- **ROI (%)**: simulated historical return on detected value bets.\n"
                "- **V9.0 vs V9.1**: each league has its own dynamics; the app automatically selects the winner."
            )

        scope_opts = ["🎯 1 Championnat ciblé" if fr else "🎯 1 Target League", f"🌍 Toutes les ligues ({len(CHAMPIONNATS)})" if fr else f"🌍 All Leagues ({len(CHAMPIONNATS)})"]
        scope_sel = st.radio("Périmètre" if fr else "Scope", scope_opts, horizontal=True, key="bench_scope")
        is_all = scope_sel.startswith("🌍")
        lig = ""
        if not is_all:
            c_opt = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
            opts = ([c_opt] if has_c else []) + list(CHAMPIONNATS.keys())
            with st.expander("🏟️ Championnat cible" if fr else "🏟️ Target League", expanded=True):
                lig = st.pills("🏟️ Championnat cible", opts, default=opts[0], selection_mode="single", label_visibility="collapsed", key="bench_lig") or opts[0]

        c1, c2 = st.columns(2)
        n_pop = c1.slider("👥 Population" if fr else "👥 Population", 20, 60, 35 if is_all else 45, step=5, key="bench_pop")
        n_gen = c2.slider("🔄 Générations" if fr else "🔄 Generations", 15, 50, 25 if is_all else 35, step=5, key="bench_gen")

        if not is_running:
            btn_lbl = "🚀 Lancer le Benchmark en tâche de fond" if fr else "🚀 Run Background Benchmark"
            if st.button(btn_lbl, type="primary", use_container_width=True):
                new_job = {"status": "running", "stop": False, "pct": 2, "txt": "⏳ Initialisation..." if fr else "⏳ Initializing...", "t0": time.time()}
                jobs["genesis_ab_bench"] = new_job
                t_bg = threading.Thread(target=_run_bench_bg_worker, args=(new_job, "all" if is_all else "single", lig, cdf, n_pop, n_gen, dict(db.get("_v4_meta", {}))), daemon=True)
                t_bg.start()
                st.rerun()
        else:
            b1, b2 = st.columns([2, 1])
            b1.button("⏳ Tâche en cours..." if fr else "⏳ Running...", disabled=True, use_container_width=True)
            if b2.button("🛑 Arrêter" if fr else "🛑 Stop", type="secondary", use_container_width=True):
                job["stop"] = True
                job["status"] = "stopped"
                st.rerun()
            _poll_running_progress(jobs)

    if isinstance(job, dict) and not is_running:
        _render_bench_results(fr, job)
        
