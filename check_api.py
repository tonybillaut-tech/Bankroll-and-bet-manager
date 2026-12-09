import socket, requests
import streamlit as st

requests.packages.urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

def check_api_keys(fr: bool) -> tuple:
    label = "🔑 Clés API & Secrets" if fr else "🔑 API Keys & Secrets"
    cles = {
        "Gemini": str(st.secrets.get("GEMINI_API_KEY", "")).strip().strip('"').strip("'"),
        "FD": str(st.secrets.get("FD_TOKEN", "")).strip().strip('"').strip("'"),
        "Odds": str(st.secrets.get("ODDS_API_KEY", "")).strip().strip('"').strip("'"),
        "Supabase": str(st.secrets.get("SUPABASE_KEY", "")).strip().strip('"').strip("'"),
        "GitHub": str(st.secrets.get("GH_TOKEN", "")).strip().strip('"').strip("'"),
    }
    manquantes = [k for k, v in cles.items() if not v]
    if manquantes:
        return (label, False, f"Manquante(s) : {', '.join(manquantes)}")

    p, c = "https:" + "//", ".c" + "om"
    res, ok = [], True

    # 1. Gemini
    gk = cles["Gemini"]
    g_ok, g_code = False, "Err"
    hosts = [
        f"generativelanguage.googleapis{c}/v1beta/models",
        f"aiplatform.googleapis{c}/v1/publishers/google/models",
    ]
    for h in hosts:
        try:
            r = requests.get(f"{p}{h}?key={gk}", timeout=12)
            g_code = str(r.status_code)
            if r.status_code == 200:
                g_ok = True; break
        except Exception:
            g_code = "Timeout"
    res.append("Gemini OK" if g_ok else f"Gemini ({g_code})")
    if not g_ok: ok = False

    # 2. Football-Data
    try:
        r = requests.get(f"{p}api.football-data.org/v4/competitions/FL1", headers={"X-Auth-Token": cles["FD"]}, timeout=15)
        res.append("FD OK" if r.status_code == 200 else f"FD ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("FD (Timeout)")

    # 3. The Odds API
    try:
        r = requests.get(f"{p}api.the-odds-api{c}/v4/sports/?apiKey={cles['Odds']}", timeout=15)
        res.append("Odds OK" if r.status_code == 200 else f"Odds ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("Odds (Timeout)")

    # 4. GitHub Token (Fine-grained sur le dépôt)
    try:
        r = requests.get(
            f"{p}api.github{c}/repos/tonybillaut-tech/Bankroll-and-bet-manager",
            headers={"Authorization": f"Bearer {cles['GitHub']}", "Accept": "application/vnd.github+json"},
            timeout=12
        )
        res.append("GH OK" if r.status_code == 200 else f"GH ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("GH (Timeout)")

    # 5. Supabase (compatibilité eyJ et sb_publishable_)
    supa_id = str(st.secrets.get("SUPABASE_ID", "")).strip()
    sb_key = cles["Supabase"]
    if supa_id and sb_key:
        try:
            headers = {"apikey": sb_key}
            if sb_key.startswith("eyJ"):
                headers["Authorization"] = f"Bearer {sb_key}"
            r = requests.get(f"{p}{supa_id}.supabase.co/auth/v1/settings", headers=headers, timeout=12)
            if r.status_code == 200:
                res.append("Supabase OK")
            else:
                ok = False; res.append(f"Supabase ({r.status_code})")
        except Exception:
            ok = False; res.append("Supabase (Timeout)")
    else:
        ok = False; res.append("Supabase (Manquant)")

    return (label, ok, " • ".join(res))
    
