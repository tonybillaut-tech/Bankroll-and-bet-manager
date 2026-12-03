_HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Accept": "text/csv,text/plain,*/*", "Referer": "https://football-data.co.uk"}

def fetch_data(fd_code, csv_code):
    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        try:
            r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/new/", cc, ".csv"]), headers=_HDRS, timeout=15)
            if r.status_code == 200:
                df = _prep_df(r.content.decode("utf-8", errors="replace"))
                if len(df) >= 65: return df, True
        except Exception as e: print(f"  err NEW {cc}: {e}", flush=True)
    elif csv_code not in ("CL", "WC"):
        dfs = []
        for s in _saisons_auto():
            try:
                r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"]), headers=_HDRS, timeout=15)
                if r.status_code == 200:
                    d_s = _prep_df(r.content.decode("cp1252", errors="replace"))
                    if not d_s.empty: dfs.append(d_s)
            except Exception as e: print(f"  err CSV {s}/{csv_code}: {e}", flush=True)
        if dfs:
            df_all = pd.concat(dfs[::-1], ignore_index=True).tail(180).reset_index(drop=True)
            if len(df_all) >= 65: return df_all, True
    r = requests.get("".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/", fd_code, "/matches?status=FINISHED"]), headers={"X-Auth-Token": FD_TOKEN}, timeout=20)
    rows = []
    if r.status_code == 200:
        for m in r.json().get("matches", []):
            ft = m.get("score", {}).get("fullTime", {})
            hg, ag = ft.get("home"), ft.get("away")
            if hg is not None and ag is not None:
                rows.append({"HomeTeam": m["homeTeam"].get("shortName") or m["homeTeam"]["name"], "AwayTeam": m["awayTeam"].get("shortName") or m["awayTeam"]["name"], "FTHG": int(hg), "FTAG": int(ag), "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})
    else: print(f"  API {fd_code} HTTP {r.status_code}", flush=True)
    return pd.DataFrame(rows).tail(180).reset_index(drop=True), False
    
