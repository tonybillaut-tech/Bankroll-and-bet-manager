from datetime import datetime
import math
import re
from database import load_db, save_db
from i18n import get_lang, t
from moteur import get_cap
from panier_clean import is_kickoff_expired, kickoff_sort_key, now_paris, render_panier_best
import streamlit as st

PANIER_TAGS = ("🛒", "Panier", "📝", "Brouillon")


def _is_panier(p):
  return isinstance(p, dict) and any(
      k in str(p.get("Statut", "")) for k in PANIER_TAGS
  )


def _get_uid(db):
  if isinstance(db, dict):
    vu = {k.lower().strip(): k for k in db if k != "_v4_meta"}
    vals = [
        st.session_state.get(k)
        for k in (
            "user_id",
            "user",
            "username",
            "pseudo",
            "login",
            "current_user",
        )
    ] + list(st.session_state.values())
    for v in vals:
      if isinstance(v, str):
        s = v.strip().lower()
        for cand in (
            s,
            f"user_{s}",
            s[5:] if s.startswith("user_") else "",
        ):
          if cand in vu:
            return vu[cand]
  return str(
      st.session_state.get("user_id") or st.session_state.get("user") or ""
  ).strip()


def _dd_factor(u):
  if not st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)):
    return 1.0
  losses = 0
  for p in reversed(u.get("paris") or []):
    if not isinstance(p, dict):
      continue
    s = str(p.get("Statut", ""))
    if "❌" in s or "Perdu" in s:
      losses += 1
    elif "✅" in s or "Gagné" in s:
      break
  return 0.5 if losses >= 3 else 1.0


def _del_panier_item(uid: str, idx: int, match_name: str, prono: str, fr: bool):
  db = load_db()
  if not isinstance(db, dict):
    return
  t_uid = uid if uid in db else _get_uid(db)
  plist = (db.get(t_uid) or {}).get("paris")
  if not isinstance(plist, list):
    return
  if (
      0 <= idx < len(plist)
      and isinstance(plist[idx], dict)
      and plist[idx].get("Match") == match_name
  ):
    plist.pop(idx)
  else:
    for i, p in enumerate(plist):
      if (
          _is_panier(p)
          and p.get("Match") == match_name
          and (p.get("Pronostic") or "") == prono
      ):
        plist.pop(i)
        break
    else:
      return
  db[t_uid]["paris"] = plist
  save_db(db)
  st.session_state["flash_msg"] = (
      f"🗑️ Retiré : {match_name}" if fr else f"🗑️ Removed: {match_name}"
  )


def _clear_all_panier(uid: str, fr: bool):
  db = load_db()
  if not isinstance(db, dict):
    return
  t_uid = uid if uid in db else _get_uid(db)
  if isinstance(db.get(t_uid), dict):
    db[t_uid]["paris"] = [
        p for p in (db[t_uid].get("paris") or []) if not _is_panier(p)
    ]
    save_db(db)
    st.session_state["flash_msg"] = (
        "🧹 Panier vidé !" if fr else "🧹 Bet slip cleared!"
    )


def render_panier(*args):
  fr = get_lang() == "fr"
  st.subheader(
      "🛒 Mon Panier & Créateur de Combinés"
      if fr
      else "🛒 My Bet Slip & Accumulator Builder"
  )
  if st.session_state.get("flash_msg"):
    st.toast(st.session_state.pop("flash_msg"))

  db = load_db()
  uid = _get_uid(db)
  u = db.get(uid, {}) if (uid and isinstance(db, dict)) else {}
  cap, r_cur, dd_m = (
      get_cap(u),
      float(st.session_state.get("risque_max", u.get("risque_max") or 5.0)),
      _dd_factor(u),
  )
  paris = u.get("paris") if isinstance(u.get("paris"), list) else []

  now = now_paris()
  kept, expired = [], []
  for p in paris:
    (
        expired.append(str(p.get("Match", "Match")))
        if (_is_panier(p) and is_kickoff_expired(p, now))
        else kept.append(p)
    )
  if expired:
    paris = kept
    u["paris"] = paris
    if uid:
      db[uid] = u
      save_db(db)
    st.info(
        f"🧹 **{len(expired)} match(s) expiré(s) retiré(s) :**"
        f" {', '.join(expired)}"
        if fr
        else (
            f"🧹 **{len(expired)} expired match(es) removed:**"
            f" {', '.join(expired)}"
        )
    )

  items = sorted(
      [(i, p) for i, p in enumerate(paris) if _is_panier(p)],
      key=lambda x: kickoff_sort_key(x[1], x[0], now),
  )
  if not items:
    st.info(
        "🛒 **Ton panier est vide.** Analyse un match dans **`⚽ Analyse`** puis"
        " clique sur **`🛒 Panier`**."
        if fr
        else (
            "🛒 **Your bet slip is empty.** Analyze a match in **`⚽ Analysis`**"
            " then click **`🛒 Bet Slip`**."
        )
    )
    return

  c1, c2 = st.columns((2.4, 1.1))
  c1.caption(
      f"💰 Capital : **{cap:.2f} €** • Risque max : **{r_cur:.1f} %** •"
      f" **{len(items)}** sélection(s)"
      if fr
      else (
          f"💰 Bankroll: **{cap:.2f} €** • Max risk: **{r_cur:.1f}%** •"
          f" **{len(items)}** selection(s)"
      )
  )
  c2.button(
      "🧹 Vider" if fr else "🧹 Clear",
      key="pn_clear_all",
      on_click=_clear_all_panier,
      args=(uid, fr),
      use_container_width=True,
  )
  render_panier_best(items, fr)
  sel_cb = []

  for idx_b, pb in items:
    m_b, pr_b = pb.get("Match", "Match"), pb.get("Pronostic") or ""
    ko_b, dt_b = (
        str(pb.get("Kickoff") or "").strip(),
        str(pb.get("Date") or "").strip(),
    )
    c_init = float(pb.get("Cote_init", pb.get("Cote", 1.0)) or 1.0)
    ms_b = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
    c_cur = float(pb.get("Cote", c_init) or c_init)
    is_h = "Humain" in str(pb.get("Moteur", ""))
    has_val = is_h or ms_b > 0.0
    skey = re.sub(r"\W+", "_", f"{m_b}_{pr_b}_{ko_b}_{idx_b}")
    t_line = (
        f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** `{ko_b}`"
        if ko_b
        else (
            f"📅 **{'Ajouté le' if fr else 'Added on'} :** `{dt_b}`"
            if dt_b
            else ""
        )
    )

    with st.container(border=True):
      badge = (
          (
              "👤 Humain"
              if is_h
              else (
                  f"{pb.get('Moteur', '🤖 IA')} •"
                  f" {'💎 Value' if has_val else '⏳ Attente'}"
              )
          )
          if fr
          else (
              "👤 Manual"
              if is_h
              else (
                  f"{pb.get('Moteur', '🤖 AI')} •"
                  f" {'💎 Value' if has_val else '⏳ Waiting'}"
              )
          )
      )
      st.markdown(
          f"**{m_b}** `{badge}`\n\n{t_line}\n\n👉 `{pr_b}` • {c_init:.2f} →"
          f" **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`) • **{ms_b:.2f} €**"
      )
      if len(items) >= 2 and st.toggle(
          "🎫 Combiné" if fr else "🎫 Accumulator", key=f"pn_tgl_{skey}"
      ):
        sel_cb.append((idx_b, pb, c_cur, has_val))

      bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
      if bc1.button(
          "✏️ Rouvrir" if fr else "✏️ Reopen",
          key=f"pn_ed_{skey}",
          use_container_width=True,
      ):
        pts = re.sub(r"\s*\([^)]*\)\s*$", "", m_b).strip().split(" vs ", 1)
        st.session_state["edit_draft"] = {
            "code": pb.get("Code", ""),
            "eq1": pts[0] if pts else "",
            "eq2": pts[1] if len(pts) > 1 else "",
            "c3": pb.get("Cotes3")
            or [
                c_cur if "(1)" in pr_b else None,
                c_cur if "(N)" in pr_b else None,
                c_cur if "(2)" in pr_b else None,
            ],
            "kickoff": ko_b,
        }
        st.session_state["active_tab"], st.query_params["tab"] = (
            t("nav_analyse"),
            "analyse",
        )
        st.rerun()

      if has_val and bc2.button(
          f"▶️ {ms_b:.2f} €",
          key=f"pn_go_{skey}",
          type="primary",
          use_container_width=True,
      ):
        paris[idx_b]["Statut"], u["paris"] = "⏳ En cours", paris
        if uid:
          db[uid] = u
          save_db(db)
        st.session_state["flash_msg"] = (
            f"▶️ Pari validé : {m_b} @ {c_cur:.2f}"
            if fr
            else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"
        )
        st.rerun()
      elif not has_val:
        bc2.button(
            "🔒 Sans Value" if fr else "🔒 No Value",
            key=f"pn_lk_{skey}",
            disabled=True,
            use_container_width=True,
        )

      bc3.button(
          "🗑️",
          key=f"pn_del_{skey}",
          on_click=_del_panier_item,
          args=(uid, idx_b, str(m_b), str(pr_b), fr),
          use_container_width=True,
      )

  if len(sel_cb) >= 2:
    st.divider()
    c_tot = round(math.prod(x[2] for x in sel_cb), 2)
    no_val = [x[1].get("Match", "Match") for x in sel_cb if not x[3]]
    st.markdown(
        f"### 🎫 Combiné ({len(sel_cb)}) • Cote : **{c_tot:.2f}**"
        if fr
        else f"### 🎫 Accumulator ({len(sel_cb)}) • Odds: **{c_tot:.2f}**"
    )
    if no_val:
      st.warning(
          f"🛡️ **Bloqué** : **{', '.join(no_val)}** sans Value Bet."
          if fr
          else f"🛡️ **Locked**: **{', '.join(no_val)}** has no Value Bet."
      )
    else:
      k_cb = min(
          max(0.50, round(cap * (r_cur / 350.0) * dd_m, 2)),
          max(0.50, float(cap)),
      )
      m_cb = st.number_input(
          "Mise (€)" if fr else "Stake (€)",
          0.50,
          max(1.0, float(cap)),
          k_cb,
          step=0.50,
          key="pn_cb_mise",
      )
      if st.button(
          f"📥 {'Valider' if fr else 'Place'} ({m_cb:.2f} € →"
          f" {round(m_cb * c_tot, 2):.2f} €)",
          key="pn_cb_go",
          type="primary",
          use_container_width=True,
      ):
        paris.append({
            "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "Code": sel_cb[0][1].get("Code", "CUP"),
            "Moteur": (
                "👤 Humain"
                if all("Humain" in str(x[1].get("Moteur", "")) for x in sel_cb)
                else "🎫 Combiné"
            ),
            "Match": " + ".join(x[1].get("Match", "") for x in sel_cb),
            "Pronostic": " | ".join(x[1].get("Pronostic", "") for x in sel_cb),
            "Cote": c_tot,
            "Mise (€)": round(float(m_cb), 2),
  
