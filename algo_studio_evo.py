from datetime import datetime, timezone
import streamlit as st
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_io import persist_custom_algos
from state_sync import persist_ai_evolution_state


def render_candidate_banner(db: dict, ukey: str, saved_algos: dict, apply_genes_fn, fr: bool):
    """Affiche l'alerte de mise à jour nocturne IA avec sauvegarde N-1 automatique."""
    cand = st.session_state.get("_ai_candidate_update")
    if not isinstance(cand, dict) or not cand.get("pending"):
        return

    target_name = str(cand.get("algo_name") or "").strip()
    new_genes = cand.get("genes")
    if not target_name or not isinstance(new_genes, dict):
        return

    reason = cand.get("reason") or (
        "Diagnostic des derniers résultats terminé : une configuration plus performante a été détectée."
        if fr else
        "Latest results diagnosed: a higher-performing configuration was detected."
    )
    f_new = FORMULA_LABELS.get(str(new_genes.get("formula", "hybrid")), "⚖️ Hybride Linéaire")
    roi_gain = cand.get("roi_delta")
    gain_badge = f" (**{roi_gain:+.1f}% ROI**)" if isinstance(roi_gain, (int, float)) else ""

    with st.container(border=True):
        st.markdown(
            f"#### 💡 {'Mise à jour IA recommandée pour' if fr else 'Recommended AI update for'} 🛠️ {target_name}"
        )
        st.info(reason)
        st.caption(
            f"🧬 {'Nouvelle formule proposée' if fr else 'Proposed formula'} : **{f_new}**{gain_badge}"
        )

        c_app, c_ign = st.columns(2)
        if c_app.button(
            "✅ Appliquer (avec sauvegarde)" if fr else "✅ Apply (with backup)",
            key="btn_cand_apply",
            type="primary",
            use_container_width=True,
        ):
            backups = dict(st.session_state.get("_ai_backup_algos") or {})
            if target_name in saved_algos:
                backups[target_name] = {
                    "saved_at": datetime.now(timezone.utc).isoformat(),
                    "genes": dict(saved_algos[target_name]),
                }

            merged_genes = {**DEFAULT_GENES, **new_genes}
            saved_algos[target_name] = merged_genes
            persist_custom_algos(db, ukey, saved_algos)

            st.session_state["_ai_backup_algos"] = backups
            st.session_state["_ai_candidate_update"] = None
            st.session_state["_ai_has_pending_update"] = False
            st.session_state["st_edit_sel"] = target_name
            st.session_state["_st_loaded_name"] = target_name
            st.session_state["st_algo_name"] = target_name
            apply_genes_fn(merged_genes)

            persist_ai_evolution_state(ukey, None, backups)
            st.session_state["_st_flash"] = (
                f"✅ {target_name} mis à jour ! L'ancienne version a été archivée en secours."
                if fr else
                f"✅ {target_name} updated! Previous version archived as backup."
            )
            st.rerun()

        if c_ign.button(
            "Ignorer" if fr else "Dismiss",
            key="btn_cand_dismiss",
            use_container_width=True,
        ):
            st.session_state["_ai_candidate_update"] = None
            st.session_state["_ai_has_pending_update"] = False
            persist_ai_evolution_state(ukey, None, st.session_state.get("_ai_backup_algos"))
            st.rerun()


def archive_version_before_save(ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict):
    """Archive l'ancienne version N-1 dans Supabase si le modèle existant est modifié."""
    if algo_name in saved_algos and saved_algos[algo_name] != genes_cur:
        backups = dict(st.session_state.get("_ai_backup_algos") or {})
        backups[algo_name] = {
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "genes": dict(saved_algos[algo_name]),
        }
        st.session_state["_ai_backup_algos"] = backups
        persist_ai_evolution_state(ukey, st.session_state.get("_ai_candidate_update"), backups)


def render_rollback_box(db: dict, ukey: str, saved_algos: dict, algo_name: str, apply_genes_fn, fr: bool):
    """Affiche l'encart de restauration N-1 si une version archivée existe pour ce modèle."""
    backups = st.session_state.get("_ai_backup_algos") or {}
    bk_entry = backups.get(algo_name) if isinstance(backups, dict) else None
    if not isinstance(bk_entry, dict) or not isinstance(bk_entry.get("genes"), dict):
        return

    old_genes = bk_entry["genes"]
    old_formula = FORMULA_LABELS.get(str(old_genes.get("formula", "hybrid")), "⚖️ Hybride Linéaire")
    saved_date = str(bk_entry.get("saved_at", ""))[:10]

    with st.expander(
        f"⏪ {'Version précédente disponible' if fr else 'Previous version available'} ({saved_date})",
        expanded=False,
    ):
        st.caption(
            f"🧬 {old_formula} • Fenêtre **{old_genes.get('window', 10)}m** • Seuil **{float(old_genes.get('min_prob', 50)):.0f}%**"
        )
        if st.button(
            "↩️ Restaurer l'ancienne version" if fr else "↩️ Restore previous version",
            key="st_btn_rollback",
            use_container_width=True,
        ):
            next_backups = dict(backups)
            if algo_name in saved_algos:
                next_backups[algo_name] = {
                    "saved_at": datetime.now(timezone.utc).isoformat(),
                    "genes": dict(saved_algos[algo_name]),
                }
            restored = {**DEFAULT_GENES, **old_genes}
            saved_algos[algo_name] = restored
            persist_custom_algos(db, ukey, saved_algos)
            st.session_state["_ai_backup_algos"] = next_backups
            apply_genes_fn(restored)
            persist_ai_evolution_state(ukey, st.session_state.get("_ai_candidate_update"), next_backups)
            st.session_state["_st_flash"] = (
                f"↩️ Ancienne version de **{algo_name}** restaurée !"
                if fr else
                f"↩️ Previous version of **{algo_name}** restored!"
            )
            st.rerun()
