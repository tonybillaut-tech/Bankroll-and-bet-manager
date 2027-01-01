from database import load_db, save_db
from onglets.panier.calculs import eval_panier_item, is_kickoff_expired, now_paris
from onglets.panier_actions import is_p
from telegram_alerter import send_panier_top_telegram


def _alert_signature(item: dict) -> str:
    return f"{item.get('match', '')}|{item.get('prono', '')}|{float(item.get('cote', 0.0)):.2f}"


def run_auto_panier_alerts(min_edge: float = 5.0) -> tuple[bool, str]:
    db = load_db()
    if not isinstance(db, dict):
        return False, "Base Supabase inaccessible"

    now = now_paris()
    scored = []
    pending_refs = []

    for uid, u in db.items():
        if str(uid).startswith("_") or not isinstance(u, dict):
            continue
        for p in (u.get("paris") or []):
            if is_p(p) and not is_kickoff_expired(p, now):
                ev_item = eval_panier_item(p, fr=True)
                sig = _alert_signature(ev_item)
                if p.get("tg_alert_sig") == sig:
                    continue
                scored.append(ev_item)
                pending_refs.append((p, sig))

    if not scored:
        return True, "Aucune nouvelle opportunité à notifier"

    scored.sort(key=lambda x: (x["score"], x["ev"], x["proba"]), reverse=True)
    ok, msg = send_panier_top_telegram(scored, fr=True, force=False, min_edge=min_edge)

    if ok and "envoy" in str(msg).lower():
        for p, sig in pending_refs:
            p["tg_alert_sig"] = sig
        save_db(db)

    return ok, msg


if __name__ == "__main__":
    ok, res = run_auto_panier_alerts(min_edge=5.0)
    print(f"[SmartStake Alert] ok={ok} | {res}")
