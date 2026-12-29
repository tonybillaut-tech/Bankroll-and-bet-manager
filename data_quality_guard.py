from datetime import datetime, timedelta
import unicodedata
import pandas as pd

def _nk(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii")
    return "".join(ch for ch in s.lower() if ch.isalnum())

def _parse_dates_flexible(s: pd.Series) -> pd.Series:
    raw = s.astype(str).str.strip()
    iso_mask = raw.str.match(r"^\d{4}-\d{2}-\d{2}")
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if iso_mask.any():
        out.loc[iso_mask] = pd.to_datetime(raw.loc[iso_mask], format="ISO8601", errors="coerce")
    if (~iso_mask).any():
        out.loc[~iso_mask] = pd.to_datetime(raw.loc[~iso_mask], dayfirst=True, errors="coerce")
    return out.dropna()

def _early_fail(reason: str, source_name: str) -> dict:
    return {
        "valid": False,
        "score": 0,
        "reasons": [reason],
        "summary": f"Fiabilité 0/100 ({reason})",
        "source": source_name,
    }

def audit_match_df(df: pd.DataFrame, home_team: str = "", away_team: str = "", source_name: str = "") -> dict:
    """Évalue la fiabilité statistique et chronologique d'un DataFrame de matchs (score 0..100)."""
    if not isinstance(df, pd.DataFrame) or len(df) < 8:
        return _early_fail("volume insuffisant (< 8 matchs)", source_name)

    req = {"HomeTeam", "AwayTeam", "FTHG", "FTAG"}
    if not req.issubset(df.columns):
        return _early_fail("colonnes manquantes", source_name)

    score = 100
    reasons = []
    sub = df.copy()
    sub["FTHG"] = pd.to_numeric(sub["FTHG"], errors="coerce")
    sub["FTAG"] = pd.to_numeric(sub["FTAG"], errors="coerce")
    sub = sub.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).reset_index(drop=True)
    if len(sub) < 8:
        return _early_fail("lignes valides < 8", source_name)

    # 1. Matchs miroirs (équipe contre elle-même)
    kh_s = sub["HomeTeam"].map(_nk)
    ka_s = sub["AwayTeam"].map(_nk)
    self_matches = int((kh_s == ka_s).sum())
    if self_matches > 0:
        score -= 50
        reasons.append(f"{self_matches} match(s) miroir(s) détecté(s)")

    # 2. Réalisme des buts
    tot_goals = sub["FTHG"] + sub["FTAG"]
    avg_g = float(tot_goals.mean())
    if not (1.2 <= avg_g <= 5.2):
        score -= 35
        reasons.append(f"moyenne de buts aberrante ({avg_g:.2f}/match)")
    if int((tot_goals > 15).sum()) > 0:
        score -= 35
        reasons.append("score aberrant (> 15 buts)")

    # 3. Cohérence chronologique réelle, fraîcheur & rafales sur un même jour
    if "Date" in sub.columns:
        dts = _parse_dates_flexible(sub["Date"])
        if len(dts) >= max(6, int(len(sub) * 0.8)):
            span_days = int((dts.max() - dts.min()).days)
            uniq_days = int(dts.dt.date.nunique())
            if len(sub) >= 15 and (span_days < 20 or uniq_days < 4):
                score -= 50
                reasons.append(f"dates synthétiques ({len(sub)} matchs sur {span_days}j)")

            # Détection de plusieurs matchs le même jour pour une même équipe (artefact RSS)
            sub_dt = sub.loc[dts.index].copy()
            sub_dt["_day"] = dts.dt.date
            sub_dt["_kh"] = kh_s.loc[dts.index]
            sub_dt["_ka"] = ka_s.loc[dts.index]
            day_clubs = pd.concat([
                sub_dt[["_day", "_kh"]].rename(columns={"_kh": "club"}),
                sub_dt[["_day", "_ka"]].rename(columns={"_ka": "club"}),
            ])
            same_day_dups = int((day_clubs.value_counts() > 1).sum())
            if same_day_dups > 0:
                score -= min(45, same_day_dups * 15)
                reasons.append(f"{same_day_dups} doublon(s) le même jour")

            now_dt = datetime.now()
            if dts.max() > (now_dt + timedelta(days=2)):
                score -= 40
                reasons.append("matchs futurs inclus")
            age_days = int((now_dt - dts.max()).days)
            if age_days > 150:
                score -= 35
                reasons.append(f"données périmées ({age_days}j)")
        else:
            score -= 50
            reasons.append("dates absentes ou illisibles")
    else:
        score -= 50
        reasons.append("colonne Date absente")

    # 4. Équilibre domicile / extérieur (tolérance élargie pour collecte ciblée RSS/Clubs)
    is_targeted = any(k in str(source_name or "").lower() for k in ("rss", "presse", "club"))
    max_delta_allowed = 12 if is_targeted else 5
    h_cnt = kh_s.value_counts()
    a_cnt = ka_s.value_counts()
    all_clubs = set(h_cnt.index).union(set(a_cnt.index))
    if len(all_clubs) >= 6:
        imbalances = [abs(int(h_cnt.get(c, 0)) - int(a_cnt.get(c, 0))) for c in all_clubs]
        if max(imbalances) > max_delta_allowed:
            score -= 20
            reasons.append(f"déséquilibre dom/ext (max Δ={max(imbalances)})")

    # 5. Couverture des deux équipes ciblées
    if home_team and away_team:
        kh_t, ka_t = _nk(home_team), _nk(away_team)
        all_t = pd.concat([kh_s, ka_s])
        n_h = int(all_t.apply(lambda t: bool(kh_t) and (kh_t in t or t in kh_t)).sum())
        n_a = int(all_t.apply(lambda t: bool(ka_t) and (ka_t in t or t in ka_t)).sum())
        if n_h < 2 or n_a < 2:
            score -= 40
            reasons.append(f"historique insuffisant ({home_team}:{n_h}, {away_team}:{n_a})")

    final_score = max(0, min(100, score))
    is_valid = final_score >= 65
    summary = f"Fiabilité {final_score}/100" + (f" ({', '.join(reasons)})" if reasons else " (OK)")
    return {"valid": is_valid, "score": final_score, "reasons": reasons, "summary": summary, "source": source_name}
