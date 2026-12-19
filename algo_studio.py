backup = workspace.get("previous_dna")
if isinstance(backup, dict) and isinstance(backup.get("dna"), dict):
    saved_date = str(backup.get("saved_at", ""))[:10]
    formula_label = backup.get("formula") or "Configuration N-1"
    roi_snap = backup.get("roi_snapshot")
    roi_txt = f" · ROI : {roi_snap:+.1f} %" if isinstance(roi_snap, (int, float)) else ""

    with st.expander(f"⏪ Version précédente disponible ({saved_date})", expanded=False):
        st.caption(f"Formule : {formula_label}{roi_txt}")
        if st.button("↩️ Restaurer l'ancien modèle", use_container_width=True):
            ok, msg = rollback_model(user_id, workspace, algo_name="Amy")
            if ok:
                st.success(msg)
                st.rerun(scope="app")
            else:
                st.error(msg)

