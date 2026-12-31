from database import load_db
from onglets.panier.calculs import eval_panier_item, is_kickoff_expired, now_paris
from telegram_alerter import send_panier_top_telegram

def run_auto_panier_alerts(min_edge: float = 5.0) -> tuple[bool, str]:
    db = load_db()
    if not isinstance(db, dict):
        return False, "Base Supabase inaccessible"
    now = now_paris()
    scored = []
    for uid, u in db.items():
        if str(uid).startswith("_") or not isinstance(u, dict):
            continue
        for p in (u.get("paris") or []):
            if isinstance(p, dict) and str(p.get("Statut", "")) == "🛒 Panier" and not is_kickoff_expired(p, now):
                scored.append(eval_panier_item(p, fr=True))
    if not scored:
        return True, "Aucun match actif dans le panier"
    scored.sort(key=lambda x: (x["score"], x["ev"], x["proba"]), reverse=True)
    return send_panier_top_telegram(scored, fr=True, force=False, min_edge=min_edge)

if __name__ == "__main__":
    ok, res = run_auto_panier_alerts(min_edge=5.0)
    print(f"[SmartStake Alert] ok={ok} | {res}")
