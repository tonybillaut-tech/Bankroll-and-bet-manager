def _call_gemini(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    prompt = (
        "Pari sportif 1N2. JSON strict uniquement : "
        '{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: ' + ", ".join(CHAMPIONNATS.keys()) + ' ou null", '
        '"home": "équipe domicile complète", "away": "équipe extérieur complète", '
        '"kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}.'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}] + parts}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 200,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    models = ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    last_err = ""
    r = None
    for mod in models:
        try:
            url = "https://googleapis.com" + mod + ":generateContent"
            resp = requests.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=30,
            )
            if resp.status_code == 200:
                r = resp
                break
            last_err = f"{mod} ({resp.status_code})"
        except Exception as e:
            last_err = f"{mod} (délai dépassé)" if "timed out" in str(e).lower() else str(e)
        time.sleep(0.3)
    if r is None:
        return {"err": f"Erreur réseau Gemini ({last_err})."}
    try:
        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        m_json = re.search(r"\{.*\}", txt, re.S)
        data = json.loads(m_json.group(0) if m_json else txt)
        lig_raw = str(data.get("ligue_raw") or "").strip()
        lig_match = _best_match(str(data.get("ligue") or ""), list(CHAMPIONNATS.keys()), cutoff=0.55)
        if not lig_match:
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les 37 ligues de SmartStake."}
        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
            return {"err": "Cotes 1N2 non détectées clairement."}
        return {
            "ligue": lig_match,
            "home_raw": str(data.get("home") or "").strip(),
            "away_raw": str(data.get("away") or "").strip(),
            "kickoff": _format_kickoff(data.get("kickoff")),
            "c1": round(c1, 2),
            "cn": round(cn, 2),
            "c2": round(c2, 2),
        }
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}
        
