import socket, requests
from concurrent.futures import ThreadPoolExecutor
import streamlit as st

requests.packages.urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

def _get_sess():
    try:
        from db_io import HTTP_SESS
        return HTTP_SESS
    except Exception:
        return requests

def check_api_keys(fr: bool) -> tuple:
    label = "🔑 Clés API & Secrets" if fr else "🔑 API Keys & Secrets"
    raw_keys = ("GEMINI_API_KEY", "FD_TOKEN", "ODDS_API_KEY", "SUPABASE_KEY", "SUPABASE_ID", "GH_TOKEN")
    names = ("Gemini", "FD", "Odds", "Supabase", "SupaID", "GitHub")
    cles = {n: str(st.secrets.get(k, "")).strip().strip('"').strip("'") for n, k in zip(names, raw_keys)}
    manquantes = [k for k, v in cles.items() if not v]
    if manquantes:
        return (label, False, f"Manquante(s) : {', '.join(manquantes)}")

    sess = _get_sess()
    p = "https" + "://"
    h_gem = p + "generativelanguage" + ".googleapis.com"
    h_ai = p + "aiplatform" + ".googleapis.com"
    h_fd = p + "api" + ".football-data.org"
    h_odds = p + "api" + ".the-odds-api.com"
    h_gh = p + "api" + ".github.com"

    def _chk_gemini():
        urls = (f"{h_gem}/v1beta/models?key={cles['Gemini']}", f"{h_ai}/v1/publishers/google/models?key={cles['Gemini']}")
        code = "Err"
        for u in urls:
            try:
                r = sess.get(u, timeout=10)
                code = str(r.status_code)
                if r.status_code == 200: return True, "Gemini OK"
            except Exception:
                code = "Timeout"
        return False, f"Gemini ({code})"

    def _chk_fd():
        try:
            r = sess.get(f"{h_fd}/v4/competitions/FL1", headers={"X-Auth-Token": cles["FD"]}, timeout=12)
            return r.status_code == 200, ("FD OK" if r.status_code == 200 else f"FD ({r.status_code})")
        except Exception:
            return False, "FD (Timeout)"

    def _chk_odds():
        try:
            r = sess.get(f"{h_odds}/v4/sports/?apiKey={cles['Odds']}", timeout=12)
            return r.status_code == 200, ("Odds OK" if r.status_code == 200 else f"Odds ({r.status_code})")
        except Exception:
            return False, "Odds (Timeout)"

    def _chk_gh():
        try:
            r = sess.get(
                f"{h_gh}/repos/tonybillaut-tech/Bankroll-and-bet-manager",
                headers={"Authorization": f"Bearer {cles['GitHub']}", "Accept": "application/vnd.github+json"},
                timeout=10,
            )
            return r.status_code == 200, ("GH OK" if r.status_code == 200 else f"GH ({r.status_code})")
        except Exception:
            return False, "GH (Timeout)"

    def _chk_supa():
        sb = cles["Supabase"]
        hdr = {"apikey": sb, **({"Authorization": f"Bearer {sb}"} if sb.startswith("eyJ") else {})}
        try:
            r = sess.get(f"{p}{cles['SupaID']}.supabase.co/auth/v1/settings", headers=hdr, timeout=10)
            return r.status_code == 200, ("Supabase OK" if r.status_code == 200 else f"Supabase ({r.status_code})")
        except Exception:
            return False, "Supabase (Timeout)"

    checks = (_chk_gemini, _chk_fd, _chk_odds, _chk_gh, _chk_supa)
    with ThreadPoolExecutor(max_workers=5) as ex:
        results = [f.result() for f in [ex.submit(fn) for fn in checks]]

    ok = all(r[0] for r in results)
    return (label, ok, " • ".join(r[1] for r in results))

