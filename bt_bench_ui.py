import io
import streamlit as st
import pandas as pd
from moteur import CHAMPIONNATS
from bt_bench_worker import _save_champions_to_supabase

def _is_admin_user() -> bool:
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip().lower() == "frexitony":
            return True
    for val in st.session_state.values():
        if isinstance(val, str) and val.strip().lower() == "frexitony":
            return True
    return False

def _draw_static_chart(df_plot: pd.DataFrame, ylabel: str = ""):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(6.5, 3.1), dpi=150)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#0f172a")
        colors = ["#60a5fa", "#34d399", "#f59e0b"]
        x_pos = range(len(df_plot))

        for idx, col in enumerate(df_plot.columns):
            ax.plot(x_pos, df_plot[col].values, label=col, linewidth=2.2, color=colors[idx % len(colors)])

        ax.tick_params(colors="#cbd5e1", labelsize=8)
        if df_plot.index.dtype == "object" and len(df_plot) > 10:
            clean_lbls = []
            for lbl in df_plot.index:
                val = CHAMPIONNATS.get(lbl, "")
                if isinstance(val, dict):
                    code = str(val.get("code") or val.get("fd") or val.get("id") or "")
                elif isinstance(val, (list, tuple, set)):
                    code = str(next(iter(val), ""))
                else:
                    code = str(val)
                if not code or len(code) > 8:
                    parts = str(lbl).split(" ", 1)
                    code = parts[-1][:6] if len(parts) > 1 else str(lbl)[:6]
                clean_lbls.append(code)
            step = max(1, len(clean_lbls) // 8)
            ticks = list(range(0, len(clean_lbls), step))
            ax.set_xticks(ticks)
            ax.set_xticklabels([clean_lbls[i] for i in ticks], rotation=35, ha="right", fontsize=7.5)
        else:
            step = max(1, len(df_plot) // 8)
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
        c_data = res["Classic (V9.0)"]
        a_data = res["Adaptive (V9.1)"]
        v3_data = res["Genesis V3 (DE+DC)"]

        contenders = [
            ("V9.0 Classic", c_data),
            ("V9.1 Adaptive", a_data),
            ("Genesis V3 (DE+DC)", v3_data),
        ]
        winner, win_obj = max(contenders, key=lambda x: x[1]["Fitness"])

        with st.container(border=True):
            st.markdown(f"**🏆 {'Verdict' if fr else 'Winner'} ({data['lig']}) : {winner}** (`{win_obj['Fitness']:.4f}` Fitness • `{win_obj['ROI (%)']:+.1f}%` ROI)")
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
                "Fitness": [c_data["Fitness"], a_data["Fitness"], v3_data["Fitness"]],
                "ROI (%)": [c_data["ROI (%)"], a_data["ROI (%)"], v3_data["ROI (%)"]],
                "Paris" if fr else "Bets": [c_data["Paris"], a_data["Paris"], v3_data["Paris"]],
            }, index=["Classic (V9.0)", "Adaptive (V9.1)", "Genesis V3 (DE+DC)"])
            st.dataframe(df_comp, use_container_width=True)

            if c_data.get("hist_fit") and a_data.get("hist_fit") and v3_data.get("hist_fit"):
                st.caption("📈 Fitness par génération" if fr else "📈 Fitness per Generation")
                df_cf = pd.DataFrame({
                    "Classic (V9.0)": c_data["hist_fit"],
                    "Adaptive (V9.1)": a_data["hist_fit"],
                    "Genesis V3 (DE+DC)": v3_data["hist_fit"],
                })
                df_cf.index = range(1, len(df_cf) + 1)
                _draw_static_chart(df_cf, "Fitness")

                st.caption("💰 ROI (%) par génération" if fr else "💰 ROI (%) per Generation")
                df_cr = pd.DataFrame({
                    "Classic (V9.0)": c_data["hist_roi"],
                    "Adaptive (V9.1)": a_data["hist_roi"],
                    "Genesis V3 (DE+DC)": v3_data["hist_roi"],
                })
                df_cr.index = range(1, len(df_cr) + 1)
                _draw_static_chart(df_cr, "ROI (%)")

            with st.expander("🧬 Voir les gènes optimisés (11 / 12 gènes)" if fr else "🧬 View optimized genes (11 / 12 genes)"):
                st.write("**Classic (V9.0) :**", c_data["Genes"])
                st.write("**Adaptive (V9.1) :**", a_data["Genes"])
                st.write("**Genesis V3 (DE+DC) :**", v3_data["Genes"])
    else:
        rows = data.get("rows", [])
        champs = data.get("champions", {})
        univ = data.get("universal")
        with st.container(border=True):
            tot_tested = data["wins_c"] + data["wins_a"] + data.get("wins_3", 0)
            glob_contenders = [
                ("V9.0 Classic", data["avg_fit_c"]),
                ("V9.1 Adaptive", data["avg_fit_a"]),
                ("Genesis V3 (DE+DC)", data.get("avg_fit_3", -999.0)),
            ]
            winner_glob = max(glob_contenders, key=lambda x: x[1])[0]
            st.markdown(f"**🌍 {'Verdict Global' if fr else 'Global Verdict'} ({tot_tested} ligues • {data.get('n_migrants', 0)} migrants) : {winner_glob}**")

            if is_admin:
                if champs and st.button(f"💾 Sauvegarder les {len(champs)} champions + profil Universel (Admin)" if fr else f"💾 Save {len(champs)} Champions + Universal (Admin)", type="primary", key="save_all_champs", use_container_width=True):
                    n_saved, n_mig = _save_champions_to_supabase(champs, univ)
                    st.success(f"✅ {n_saved} champions + profil Universel enregistrés ({n_mig} migrants actifs) !" if fr else f"✅ {n_saved} champions + Universal profile saved ({n_mig} active migrants)!")
            else:
                st.info("🔒 Mode consultation : la sauvegarde sur la base globale est réservée à l'administrateur." if fr else "🔒 Read-only mode: saving to the global database is restricted to the administrator.")

            df_glob = pd.DataFrame({
                "Ligues gagnées" if fr else "Leagues Won": [data["wins_c"], data["wins_a"], data.get("wins_3", 0)],
                "Fitness Moyenne" if fr else "Avg Fitness": [data["avg_fit_c"], data["avg_fit_a"], data.get("avg_fit_3", 0.0)],
                "ROI Moyen (%)" if fr else "Avg ROI (%)": [data["avg_roi_c"], data["avg_roi_a"], data.get("avg_roi_3", 0.0)],
            }, index=["Classic (V9.0)", "Adaptive (V9.1)", "Genesis V3 (DE+DC)"])
            st.dataframe(df_glob, use_container_width=True)

            if isinstance(univ, dict):
                with st.expander("🌐 38e Profil : Génome Global / Universel (CSV & nouvelles ligues)" if fr else "🌐 38th Profile: Global / Universal Genome (CSV & new leagues)"):
                    st.caption(f"Synthèse pondérée sur {univ['n_ligues']} ligues • Fitness moy: `{univ['fit']}` • ROI moy: `{univ['roi']}%`")
                    st.write(univ["genes"])

            if rows:
                df_all = pd.DataFrame(rows)
                cols_plot = [c for c in ["ROI V9.0 (%)", "ROI V9.1 (%)", "ROI V3 (%)"] if c in df_all.columns]
                _draw_static_chart(df_all.set_index("Ligue")[cols_plot], "ROI (%)")
                st.dataframe(df_all, use_container_width=True, hide_index=True)
        
