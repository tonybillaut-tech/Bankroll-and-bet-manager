import re
import pandas as pd
import streamlit as st
from i18n import t
from onglets.panier.calculs import eval_panier_item
from onglets.panier.combo import apply_panier_pick
from telegram_alerter import send_panier_top_telegram


def render_panier_best(items: list, fr: bool):
    scored = [eval_panier_item(pb, fr) for _, pb in items]
    if len(scored) < 2:
        return

    scored.sort(key=lambda x: (x["score"], x["ev"], x["proba"]), reverse=True)
    best = scored[0]
    title = f"🏆 Meilleure Opportunité du Panier : {best['match'].split(' (')[0]}" if fr else f"🏆 Top Bet Slip Opportunity: {best['match'].split(' (')[0]}"

    with st.expander(title, expanded=True):
        if best["score"] > 0:
            open_note = (" *(clique sur le bouton d'issue ci-dessous pour la verrouiller)*" if fr else " *(tap the outcome button below to lock it)*") if best.get("is_open") else ""
            steam_note = f" • `⚡ STEAM -{best['steam_pct']:.1f}%`" if best.get("has_steam") else ""
            pin_note = f" • PinFair `{best['pin_fair']:.2f}`" if best.get("pin_fair", 0.0) > 1.0 else ""
            st.success(
                f"🥇 **N°1 : {best['match']}** → `{best['prono']}` @ **{best['cote']:.2f}**{steam_note}{open_note}\n\n"
                f"📊 Proba IA : **{best['proba']:.1f}%** • Espérance (EV) : **{best['ev']:.2f}** (`{best['edge']:+.1f}%`){pin_note} • Align. marché : **{best['conf']:.0f}%** • Indice : **{best['score']:.2f}**"
                if fr else
                f"🥇 **#1: {best['match']}** → `{best['prono']}` @ **{best['cote']:.2f}**{steam_note}{open_note}\n\n"
                f"📊 AI Prob: **{best['proba']:.1f}%** • EV: **{best['ev']:.2f}** (`{best['edge']:+.1f}%`){pin_note} • Market Align: **{best['conf']:.0f}%** • Score: **{best['score']:.2f}**"
            )
        else:
            st.info(
                "⏳ Aucune sélection du panier n'affiche encore une espérance positive (`EV > 1.00`). Rouvre un match si sa cote monte !"
                if fr else
                "⏳ No selection in your slip has positive expected value (`EV > 1.00`) yet. Reopen a match if its odds drift up!"
            )

        rows = [
            {
                "#": ("🥇" if i == 1 else ("🥈" if i == 2 else ("🥉" if i == 3 else f"#{i}"))),
                ("Match & Choix" if fr else "Match & Pick"): f"{'⚡ ' if s.get('has_steam') else ''}{s['match'].split(' (')[0]} → {s['prono']}",
                ("Cote (IA)" if fr else "Odds (AI)"): f"{s['cote']:.2f} ({s['proba']:.0f}%)",
                ("EV • Ind." if fr else "EV • Score"): f"{s['ev']:.2f} • {s['score']:.2f}",
            }
            for i, s in enumerate(scored, 1)
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        if best["score"] > 0 and st.button("📲 Envoyer ce classement sur Telegram" if fr else "📲 Send Top Picks to Telegram", key="pn_tg_send", use_container_width=True):
            ok_tg, msg_tg = send_panier_top_telegram(scored, fr=fr, force=True)
            st.toast(f"✅ {msg_tg}" if ok_tg else f"⚠️ {msg_tg}")


def render_panier_card(idx_b: int, pb: dict, paris: list, db: dict, uid: str, u: dict, cap: float, r_cur: float, dd_m: float, total_items: int, fr: bool, save_fn) -> tuple | None:
    m_b, pr_b = pb.get("Match", "Match"), str(pb.get("Pronostic") or "").strip()
    has_pick = bool(pr_b)
    ko_b, dt_b = str(pb.get("Kickoff") or "").strip(), str(pb.get("Date") or "").strip()
    c_init = float(pb.get("Cote_init", pb.get("Cote", 0.0)) or 0.0)
    ms_b = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
    c_cur = float(pb.get("Cote", c_init) or c_init)

    has_steam = bool(pb.get("steam_move_alert"))
    steam_pct = abs(float(pb.get("steam_move_pct") or 0.0))
    pin_fair = float(pb.get("pinnacle_fair_odd") or 0.0)
    steam_badge = f" `⚡ STEAM -{steam_pct:.1f}%`" if has_steam else ""

    mot_raw = str(pb.get("Moteur") or ("🤖 IA" if fr else "🤖 AI")).strip()
    is_h, has_val = ("Humain" in mot_raw), (has_pick and ms_b > 0.0)
    mot_disp = "👤 Humain" if (fr and is_h) else ("👤 Manual" if is_h else mot_raw)
    skey = re.sub(r"\W+", "_", f"{m_b}_{pr_b or 'open'}_{ko_b}_{idx_b}")
    ko_lbl = "Coup d'envoi" if fr else "Kickoff"
    dt_lbl = "Ajouté le" if fr else "Added on"
    t_line = f"🕒 **{ko_lbl} :** `{ko_b}`" if ko_b else (f"📅 **{dt_lbl} :** `{dt_b}`" if dt_b else "")
    selected_for_combo = None

    with st.container(border=True):
        status_lbl = ("⚪ Issue ouverte" if fr else "⚪ Open outcome") if not has_pick else (("💎 Avantage" if fr else "💎 Value") if has_val else ("⏳ Attente" if fr else "⏳ Waiting"))
        c3_arr, p3_arr = pb.get("Cotes3"), pb.get("Probs3")
        has_p3 = isinstance(p3_arr, list) and len(p3_arr) == 3 and any(float(x or 0) > 0 for x in p3_arr)

        if has_pick:
            pr_val = float(pb.get("Proba", 0.0) or 0.0)
            pr_tag = f" • IA **{pr_val:.1f}%**" if pr_val > 0 else ""
            pin_tag = f" • PinFair `{pin_fair:.2f}`" if pin_fair > 1.0 else ""
            pick_line = f"👉 `{pr_b}` • {c_init:.2f} → **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`){pin_tag}{pr_tag} • **{ms_b:.2f} €**"
        else:
            if isinstance(c3_arr, list) and len(c3_arr) == 3 and all(c3_arr):
                c_hint = (
                    f" (1: `{c3_arr[0]:.2f}` [{float(p3_arr[0]):.0f}%] • N: `{c3_arr[1]:.2f}` [{float(p3_arr[1]):.0f}%] • 2: `{c3_arr[2]:.2f}` [{float(p3_arr[2]):.0f}%])"
                    if has_p3 else f" (1: `{c3_arr[0]:.2f}` • N: `{c3_arr[1]:.2f}` • 2: `{c3_arr[2]:.2f}`)"
                )
            else:
                c_hint = ""
            pick_line = f"⚪ *{'Aucune issue validée' if fr else 'No outcome selected'}*{c_hint}"
        st.markdown(f"**{m_b}**{steam_badge} `{mot_disp} • {status_lbl}`\n\n{t_line}\n\n{pick_line}")

        if not has_pick and isinstance(c3_arr, list) and len(c3_arr) == 3 and all(c3_arr):
            st.caption(f"🧠 {'Probabilités' if fr else 'Probabilities'} • **{mot_disp}**")
            for ci, (qcol, tag_o) in enumerate(zip(st.columns(3), ("1", "N", "2"))):
                p_sub = f"\n{float(p3_arr[ci]):.1f}%" if has_p3 else ""
                if qcol.button(f"{tag_o} ({c3_arr[ci]:.2f}){p_sub}", key=f"pn_pick_{ci}_{skey}", use_container_width=True):
                    apply_panier_pick(paris[idx_b], ci, cap, r_cur, dd_m)
                    save_fn(db, uid, u, paris)
                    st.rerun()

        if has_pick and total_items >= 2 and st.toggle("🎫 Combiné" if fr else "🎫 Accumulator", key=f"pn_tgl_{skey}"):
            selected_for_combo = (idx_b, pb, c_cur, has_val)

        bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
        if bc1.button("✏️ Rouvrir" if fr else "✏️ Reopen", key=f"pn_ed_{skey}", use_container_width=True):
            pts = re.sub(r"\s*\([^)]*\)\s*$", "", m_b).strip().split(" vs ", 1)
            c3_saved = c3_arr or [c_cur if "(1)" in pr_b else None, c_cur if "(N)" in pr_b else None, c_cur if "(2)" in pr_b else None]
            st.session_state["edit_draft"] = {"code": pb.get("Code", ""), "eq1": pts[0] if pts else "", "eq2": pts[1] if len(pts) > 1 else "", "c3": c3_saved, "kickoff": ko_b, "cup_cfg": pb.get("CupCfg") or ({"dnb": True} if "DNB" in pr_b else None)}
            st.session_state["active_tab"], st.query_params["tab"] = t("nav_analyse"), "analyse"
            st.rerun()
        if not has_pick:
            bc2.button("🔒 Issue ouverte" if fr else "🔒 Open pick", key=f"pn_open_{skey}", disabled=True, use_container_width=True)
        elif has_val and bc2.button(f"▶️ {ms_b:.2f} €", key=f"pn_go_{skey}", type="primary", use_container_width=True):
            paris[idx_b]["Statut"] = "⏳ En cours"
            save_fn(db, uid, u, paris)
            st.session_state["flash_msg"] = f"▶️ Pari validé : {m_b} @ {c_cur:.2f}" if fr else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"
            st.rerun()
        elif not has_val:
            bc2.button("🔒 Sans avantage" if fr else "🔒 No Value", key=f"pn_lk_{skey}", disabled=True, use_container_width=True)
        if bc3.button("🗑️", key=f"pn_del_{skey}", use_container_width=True) and 0 <= idx_b < len(paris):
            paris.pop(idx_b)
            save_fn(db, uid, u, paris)
            st.session_state["flash_msg"] = f"🗑️ Retiré : {m_b}" if fr else f"🗑️ Removed: {m_b}"
            st.rerun()

    return selected_for_combo
