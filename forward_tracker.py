from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from cloud_io import push_sb
from database import load_db

MAX_LEDGER_ITEMS = 600

def _norm_team(name: str) -> str:
    return "".join(ch for ch in str(name or "").lower().strip() if ch.isalnum())

def _make_pick_id(league_code: str, match_date: str, home: str, away: str, engine: str) -> str:
    return f"{league_code}|{str(match_date)[:10]}|{_norm_team(home)}|{_norm_team(away)}|{engine}"

def _parse_utc(dt_str: str) -> datetime | None:
    s = str(dt_str or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None

def log_forward_pick(
    db: dict,
    league_code: str,
    match_date: str,
    home: str,
    away: str,
    engine: str,
    side: str,
    prob_pct: float,
    odds_taken: float,
    stake: float = 1.0,
    kickoff_utc: str = "",
    sync_cloud: bool = True,
) -> tuple[bool, str]:
    if side not in ("H", "D", "A") or float(odds_taken) <= 1.01 or float(stake) <= 0:
        return False, "Paramètres de pari invalides."

    now_utc = datetime.now(timezone.utc)
    ko_dt = _parse_utc(kickoff_utc)
    if ko_dt is not None and now_utc >= ko_dt:
        return False, "Match déjà commencé : enregistrement forward-test refusé."

    meta = db.setdefault("_v4_meta", {})
    ledger = meta.setdefault("_forward_ledger", [])
    if not isinstance(ledger, list):
        ledger = []
        meta["_forward_ledger"] = ledger

    pid = _make_pick_id(league_code, match_date, home, away, engine)
    if any(isinstance(x, dict) and x.get("id") == pid for x in ledger):
        return False, "Pronostic déjà journalisé pour ce moteur."

    entry = {
        "id": pid,
        "logged_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "kickoff_utc": str(kickoff_utc or str(match_date)[:10]),
        "match_date": str(match_date)[:10],
        "league": str(league_code),
        "home": str(home).strip(),
        "away": str(away).strip(),
        "engine": str(engine),
        "side": str(side),
        "prob_pct": round(float(prob_pct), 1),
        "odds_open": round(float(odds_taken), 3),
        "odds_close": None,
        "clv_pct": None,
        "stake": round(float(stake), 2),
        "status": "PENDING",
        "ftr": None,
        "pnl": 0.0,
    }
    ledger.insert(0, entry)
    meta["_forward_ledger"] = ledger[:MAX_LEDGER_ITEMS]
    if sync_cloud:
        try:
            push_sb(meta)
        except Exception:
            pass
    return True, "Pronostic verrouillé avant coup d'envoi."

def settle_forward_ledger(db: dict, dfs_by_league: dict[str, pd.DataFrame]) -> int:
    meta = db.get("_v4_meta")
    if not isinstance(meta, dict):
        return 0
    ledger = meta.get("_forward_ledger")
    if not isinstance(ledger, list) or not ledger:
        return 0

    lookup = {}
    for lg, df in (dfs_by_league or {}).items():
        if not isinstance(df, pd.DataFrame) or df.empty:
            continue
        for _, row in df.iterrows():
            ftr = str(row.get("FTR", "")).strip()
            if ftr not in ("H", "D", "A"):
                continue
            key = (str(lg), _norm_team(row.get("HomeTeam", "")), _norm_team(row.get("AwayTeam", "")))
            odds_map = {
                "H": pd.to_numeric(row.get("B365H"), errors="coerce"),
                "D": pd.to_numeric(row.get("B365D"), errors="coerce"),
                "A": pd.to_numeric(row.get("B365A"), errors="coerce"),
            }
            lookup[key] = (ftr, odds_map, str(row.get("Date", ""))[:10])

    settled_count = 0
    for item in ledger:
        if not isinstance(item, dict) or item.get("status") != "PENDING":
            continue
        k = (str(item.get("league", "")), _norm_team(item.get("home", "")), _norm_team(item.get("away", "")))
        if k not in lookup:
            continue
        ftr, odds_map, res_date = lookup[k]
        logged_day = str(item.get("logged_at_utc", ""))[:10]
        if res_date and logged_day and res_date < logged_day:
            continue

        side = item.get("side")
        odds_open = float(item.get("odds_open", 1.0))
        stake = float(item.get("stake", 1.0))
        won = (ftr == side)
        pnl = round(stake * (odds_open - 1.0) if won else -stake, 2)

        close_val = odds_map.get(side)
        clv_pct = None
        if pd.notna(close_val) and float(close_val) > 1.01:
            c_cl = round(float(close_val), 3)
            item["odds_close"] = c_cl
            clv_pct = round(((odds_open / c_cl) - 1.0) * 100.0, 2)

        item["status"] = "WON" if won else "LOST"
        item["ftr"] = ftr
        item["pnl"] = pnl
        item["clv_pct"] = clv_pct
        settled_count += 1

    return settled_count

def render_forward_scoreboard(db: dict | None = None, fr: bool = True):
    data = db if isinstance(db, dict) else (load_db() or {})
    ledger = (data.get("_v4_meta") or {}).get("_forward_ledger") or []
    st.markdown("### ⏱️ Forward-Test Réel (Pré-Match Certifié)" if fr else "### ⏱️ Live Forward-Test (Pre-Match Certified)")
    if not ledger:
        st.caption("Aucun pronostic journalisé avant coup d'envoi pour le moment." if fr else "No pre-match picks logged yet.")
        return

    df = pd.DataFrame(ledger)
    settled = df[df["status"].isin(["WON", "LOST"])].copy()
    pending = df[df["status"] == "PENDING"]

    c1, c2 = st.columns(2)
    c1.metric("🔒 Verrouillés" if fr else "🔒 Locked", len(df), f"{len(pending)} en cours" if fr else f"{len(pending)} pending")
    if settled.empty:
        c2.metric("📈 ROI Réel" if fr else "📈 Live ROI", "—", "En attente de résultats" if fr else "Awaiting results")
        return

    wr = round((settled["status"] == "WON").mean() * 100.0, 1)
    tot_stake = float(settled["stake"].sum())
    tot_pnl = float(settled["pnl"].sum())
    roi = round((tot_pnl / max(0.01, tot_stake)) * 100.0, 1)
    valid_clv = settled["clv_pct"].dropna()
    avg_clv = f" • CLV {valid_clv.mean():+.1f}%" if not valid_clv.empty else ""
    c2.metric("📈 ROI Réel" if fr else "📈 Live ROI", f"{roi:+.1f}%", f"{wr:.1f}% ({int((settled['status'] == 'WON').sum())}/{len(settled)}){avg_clv}")

    summary = settled.groupby("engine", as_index=False).agg(
        Paris=("id", "count"),
        Gagnes=("status", lambda s: int((s == "WON").sum())),
        Mise=("stake", "sum"),
        Gain=("pnl", "sum"),
        CLV=("clv_pct", "mean"),
    )
    rows = []
    for _, r in summary.sort_values("Gain", ascending=False).iterrows():
        p_n = int(r["Paris"])
        rows.append({
            ("Moteur" if fr else "Engine"): r["engine"],
            ("Paris" if fr else "Bets"): p_n,
            "%": f"{(r['Gagnes'] / max(1, p_n) * 100.0):.0f}%",
            ("Rend. %" if fr else "ROI %"): f"{(r['Gain'] / max(0.01, r['Mise']) * 100.0):+.1f}%",
            ("CLV %" if fr else "CLV %"): f"{r['CLV']:+.1f}%" if pd.notna(r["CLV"]) else "—",
        })
    html = pd.DataFrame(rows).to_html(index=False, border=0)
    st.markdown(f'<div class="ss-tbl-wrap">{html}</div>', unsafe_allow_html=True)
