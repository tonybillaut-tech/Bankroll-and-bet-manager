import requests
import streamlit as st

def check_api_keys(fr: bool) -> tuple:
    label = "🔑 Clés API & Secrets" if fr else "🔑 API Keys & Secrets"
    cles = {
        "Gemini": str(st.secrets.get("GEMINI_API_KEY", "")).strip(),
        "FD": str(st.secrets.get("FD_TOKEN", "")).strip(),
        "Odds": str(st.secrets.get("ODDS_API_KEY", "")).strip(),
        "Supabase": str(st.secrets.get("SUPABASE_KEY", "")).strip(),
        "GitHub": str(st.secrets.get("GH_TOKEN", "")).strip(),
    }
    manquantes = [k for k, v in cles.items() if not v]
    if manquantes:
        return (label, False, f"Manquante(s) : {', '.join(manquantes)}")

    res, ok = [], True

    gk = cles["Gemini"]
    ep = (
        "https://googleapis.com"
        if gk.startswith("AQ.")
        else "https://googleapis.com"
    )
    try:
        r = requests.post(f"{ep}?key={gk}", json={"contents": [{"role": "user", "parts": [{"text": "OK"}]}]}, timeout=10)
        res.append("Gemini OK" if r.status_code == 200 else f"Gemini ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("Gemini (Timeout)")

    try:
        r = requests.get("https://football-data.org", headers={"X-Auth-Token": cles["FD"]}, timeout=8)
        res.append("FD OK" if r.status_code == 200 else f"FD ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("FD (Timeout)")

    try:
        r = requests.get(f"https://the-odds-api.com{cles['Odds']}", timeout=8)
        res.append("Odds OK" if r.status_code == 200 else f"Odds ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("Odds (Timeout)")

    try:
        r = requests.get("https://github.com", headers={"Authorization": f"Bearer {cles['GitHub']}"}, timeout=8)
        res.append("GH OK" if r.status_code == 200 else f"GH ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("GH (Timeout)")

    supa_id = str(st.secrets.get("SUPABASE_ID", "")).strip()
    if supa_id and cles["Supabase"].startswith("eyJ"):
        res.append("Supabase OK")
    else:
        ok = False; res.append("Supabase (Format)")

    return (label, ok, " • ".join(res))
