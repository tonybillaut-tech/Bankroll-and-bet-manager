import streamlit as st
import requests

def run_api_checks():
    results = []
    all_ok = True

    # 1. Vérification Gemini API
    gemini_key = st.secrets.get("GEMINI_API_KEY")
    if gemini_key:
        try:
            url = f"https://googleapis.com{gemini_key}"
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
            url = "https://football-data.org"
            headers = {"X-Auth-Token": fd_token}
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
            url = f"https://the-odds-api.com{odds_key}"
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

    # 4. Vérification GitHub (GH_TOKEN - Fine-grained sur le dépôt)
    gh_token = st.secrets.get("GH_TOKEN")
    if gh_token:
        try:
            url = "https://github.com"
            headers = {
                "Authorization": f"Bearer {gh_token}",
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
            url = f"https://{sb_id}.supabase.co/rest/v1/"
            headers = {
                "apikey": sb_key,
                "Authorization": f"Bearer {sb_key}"
            }
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code in (200, 404):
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
        
