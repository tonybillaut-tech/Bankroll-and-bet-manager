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

    res, ok = [], True

    # 1. Gemini (URLs assemblées pour éviter toute troncature mobile)
    gk = cles["Gemini"]
    g_ok, g_code = False, "Err"
    eps = [
        "https://" + "https://googleapis.com",
        "https://" + "https://googleapis.com",
        "https://" + "https://googleapis.com",
    ]
    for ep in eps:
        try:
            r = requests.post(f"{ep}?key={gk}", json={"contents": [{"role": "user", "parts": [{"text": "OK"}]}]}, timeout=12)
            g_code = str(r.status_code)
            if r.status_code == 200:
                g_ok = True; break
        except Exception:
            g_code = "Timeout"
    res.append("Gemini OK" if g_ok else f"Gemini ({g_code})")
    if not g_ok: ok = False

    # 2. Football-Data
    try:
        u_fd = "https://" + "api.football-data.org/v4/competitions/FL1"
        r = requests.get(u_fd, headers={"X-Auth-Token": cles["FD"]}, timeout=15)
        res.append("FD OK" if r.status_code == 200 else f"FD ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("FD (Timeout)")

    # 3. The Odds API
    try:
        u_od = "https://" + f"https://the-odds-api.com{cles['Odds']}"
        r = requests.get(u_od, timeout=15)
        res.append("Odds OK" if r.status_code == 200 else f"Odds ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("Odds (Timeout)")

    # 4. GitHub Token
    try:
        u_gh = "https://" + "https://github.com"
        r = requests.get(u_gh, headers={"Authorization": f"Bearer {cles['GitHub']}"}, timeout=12)
        res.append("GH OK" if r.status_code == 200 else f"GH ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("GH (Timeout)")

    # 5. Supabase
    supa_id = str(st.secrets.get("SUPABASE_ID", "")).strip()
    if supa_id and cles["Supabase"].startswith("eyJ"):
        res.append("Supabase OK")
    else:
        ok = False; res.append("Supabase (Format)")

    return (label, ok, " • ".join(res))
