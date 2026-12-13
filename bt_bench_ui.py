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
        
