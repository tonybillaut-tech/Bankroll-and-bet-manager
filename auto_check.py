import streamlit as st
import requests

def run_api_checks():
    results = []
    all_ok = True

    # 1. Vérification Gemini API
    gemini_key = st.secrets.get("GEMINI_API_KEY")
    if gemini_key:
        try:
            host = "generativelanguage." + "googleapis.com"
            url = f"https://{host}/v1beta/models?key={str(gemini_key).strip()}"
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                results.append("Gemini OK")
            else:
                results.append(f"Gemini ({r.status_code})")
                all_ok = False
        except Exception:
            results.append("Gemini (Erreur)")
            all_ok = False
    else:
        results.append("Gemini (Manquant)")
        all_ok = False

    # 2. Vérification Football-Data (FD_TOKEN)
    fd_token = st.secrets.get("FD_TOKEN")
    if fd_token:
        try:
            host = "api." + "football-data.org"
            url = f"https://{host}/v4/competitions"
            headers = {"X-Auth-Token": str(fd_token).strip()}
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code == 200:
                results.append("FD OK")
            else:
                results.append(f"FD ({r.status_code})")
                all_ok = False
        except Exception:
            results.append("FD (Erreur)")
            all_ok = False
    else:
        results.append("FD (Manquant)")
        all_ok = False

    # 3. Vérification The Odds API (ODDS_API_KEY)
    odds_key = st.secrets.get("ODDS_API_KEY")
    if odds_key:
        try:
            host = "api." + "the-odds-api.com"
            url = f"https://{host}/v4/sports/?apiKey={str(odds_key).strip()}"
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                results.append("Odds OK")
            else:
                results.append(f"Odds ({r.status_code})")
                all_ok = False
        except Exception:
            results.append("Odds (Erreur)")
            all_ok = False
    else:
        results.append("Odds (Manquant)")
        all_ok = False

    # 4. Vérification GitHub (GH_TOKEN)
    gh_token = st.secrets.get("GH_TOKEN")
    if gh_token:
        try:
            host = "api." + "github.com"
            url = f"https://{host}/repos/tonybillaut-tech/Bankroll-and-bet-manager"
            headers = {
                "Authorization": f"Bearer {str(gh_token).strip()}",
                "Accept": "application/vnd.github+json"
            }
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code == 200:
                results.append("GH OK")
            else:
                results.append(f"GH ({r.status_code})")
                all_ok = False
        except Exception:
            results.append("GH (Erreur)")
            all_ok = False
    else:
        results.append("GH (Manquant)")
        all_ok = False

    # 5. Vérification Supabase
    sb_id = st.secrets.get("SUPABASE_ID")
    sb_key = st.secrets.get("SUPABASE_KEY") or st.secrets.get("SUPABASE_ANON_KEY")
    if sb_id and sb_key:
        try:
            clean_key = str(sb_key).strip()
            url = f"https://{str(sb_id).strip()}.supabase.co/auth/v1/settings"
            headers = {"apikey": clean_key}
            if clean_key.startswith("eyJ"):
                headers["Authorization"] = f"Bearer {clean_key}"
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code == 200:
                results.append("Supabase OK")
            else:
                results.append(f"Supabase ({r.status_code})")
                all_ok = False
        except Exception:
            results.append("Supabase (Erreur)")
            all_ok = False
    else:
        results.append("Supabase (Manquant)")
        all_ok = False

    summary = " • ".join(results)
    return all_ok, summary

def render_autocheck_panel(user=None):
    all_ok, summary = run_api_checks()
    if all_ok:
        st.success(f"✅ APIs opérationnelles : {summary}")
    else:
        st.warning(f"⚠️ Statut APIs : {summary}")
    if st.button("🔄 Actualiser la vérification des APIs", key="btn_autocheck_refresh", use_container_width=True):
        st.rerun()
        
