import time
import unicodedata
import pandas as pd
from club_site_bot import fetch_clubs_official_df
from data_quality_guard import audit_match_df
from federation_bot import fetch_federation_official_df
from fotmob_bot import fetch_fotmob_df
from news_results_bot import fetch_news_results_df
from news_results_parser import unify_team_aliases
from persistent_df_cache import load_cached_df, save_cached_df
from sportsdb_bot import auto_fetch_sportsdb_df
from utils.telegram_alerter import envoyer_alerte_telegram
from web_investigator_bot import investigate_web_results_df

_SOURCE_PRIORITY = {
    "Fédération": 4,
    "FotMob Global": 4,
    "Sites Clubs": 3,
    "OpenFootball/SDB": 3,
    "Enquête Web": 2,
    "Fusion Datée": 2,
    "Presse RSS": 1,
}

# Anti-spam Telegram : mémorise l'heure de la dernière alerte par clé (max 1 alerte / 15 min)
_ALERT_COOLDOWN: dict[str, float] = {}


def _notify_throttled(key: str, titre: str, message: str, niveau: str = "WARNING", cooldown_sec: int = 900) -> None:
    now = time.time()
    if now - _ALERT_COOLDOWN.get(key, 0.0) >= cooldown_sec:
        _ALERT_COOLDOWN[key] = now
        envoyer_alerte_telegram(titre, message, niveau=niveau)


def _norm_key(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii")
    return "".join(ch for ch in s.lower() if ch.isalnum())


def _clean_match_df(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame()
    req = {"HomeTeam", "AwayTeam", "FTHG", "FTAG"}
    if not req.issubset(df.columns):
        return pd.DataFrame()

    out = df.copy()
    out["HomeTeam"] = out["HomeTeam"].astype(str).str.strip()
    out["AwayTeam"] = out["AwayTeam"].astype(str).str.strip()
    out = out[(out["HomeTeam"] != "") & (out["AwayTeam"] != "")]

    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")
    out = out.dropna(subset=["FTHG", "FTAG"]).copy()
    out["FTHG"] = out["FTHG"].astype(int)
    out["FTAG"] = out["FTAG"].astype(int)

    if "FTR" not in out.columns:
        out["FTR"] = "D"
    out.loc[out["FTHG"] > out["FTAG"], "FTR"] = "H"
    out.loc[out["FTHG"] < out["FTAG"], "FTR"] = "A"
    out.loc[out["FTHG"] == out["FTAG"], "FTR"] = "D"

    out["_k_h"] = out["HomeTeam"].map(_norm_key)
    out["_k_a"] = out["AwayTeam"].map(_norm_key)
    out = out[out["_k_h"] != out["_k_a"]]
    dedup_cols = ["Date", "_k_h", "_k_a"] if "Date" in out.columns else ["_k_h", "_k_a", "FTHG", "FTAG"]
    out = out.drop_duplicates(subset=dedup_cols, keep="last").drop(columns=["_k_h", "_k_a"])
    if "Date" in out.columns:
        out = out.sort_values("Date")
    return out.reset_index(drop=True)


def _count_team_appearances(df: pd.DataFrame, team_name: str) -> int:
    if df.empty or not team_name:
        return 0
    tk = _norm_key(team_name)
    if not tk:
        return 0
    hk = df["HomeTeam"].map(_norm_key)
    ak = df["AwayTeam"].map(_norm_key)
    return int(((hk == tk) | (ak == tk) | hk.str.contains(tk, regex=False) | ak.str.contains(tk, regex=False)).sum())


def build_multi_source_csv(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    # 0. Lecture instantanée du cache persistant frais (< 12h) uniquement s'il est assez riche (>= 20 matchs)
    cached_df, cached_lbl = load_cached_df(home_team, away_team, league_hint, max_age_hours=12.0)
    if not cached_df.empty and len(cached_df) >= 20:
        return cached_df, cached_lbl

    candidates = []
    dated_dfs = []
    diags = []

    sources = [
        ("Fédération", fetch_federation_official_df),
        ("FotMob Global", fetch_fotmob_df),
        ("OpenFootball/SDB", auto_fetch_sportsdb_df),
        ("Sites Clubs", fetch_clubs_official_df),
        ("Enquête Web", investigate_web_results_df),
        ("Presse RSS", fetch_news_results_df),
    ]

    for src_tag, fetcher in sources:
        try:
            raw_df, lg_lbl = fetcher(home_team, away_team, league_hint=league_hint)
            clean_df = _clean_match_df(raw_df)
            if clean_df.empty:
                if lg_lbl:
                    diags.append(f"{src_tag}: {lg_lbl}")
                continue

            # Unification des variantes de noms AVANT l'audit
            unified_df = unify_team_aliases(clean_df, home_team, away_team)
            if isinstance(unified_df, pd.DataFrame) and not unified_df.empty:
                clean_df = _clean_match_df(unified_df)

            rep = audit_match_df(clean_df, home_team=home_team, away_team=away_team, source_name=src_tag)
            clean_df.attrs["quality_score"] = rep["score"]
            clean_df.attrs["quality_summary"] = rep["summary"]
            clean_df.attrs["source"] = f"{src_tag} ({lg_lbl}) • {rep['summary']}"
            if "Date" in clean_df.columns and len(clean_df) > 0:
                clean_df.attrs["last_date"] = str(clean_df["Date"].iloc[-1])

            diags.append(f"{src_tag}: {rep['summary']}")

            if rep["score"] >= 35:
                dated_dfs.append((src_tag, lg_lbl, clean_df))

            if rep["valid"]:
                # Sortie anticipée uniquement si la source contient déjà un vrai historique (>= 40 matchs)
                if src_tag in ("Fédération", "FotMob Global", "OpenFootball/SDB", "Sites Clubs") and rep["score"] >= 85 and len(clean_df) >= 40:
                    best_lbl = f"{lg_lbl} ({rep['summary']})"
                    save_cached_df(clean_df, home_team, away_team, league_hint, best_lbl)
                    return clean_df, best_lbl
                prio = _SOURCE_PRIORITY.get(src_tag, 1)
                candidates.append((prio, rep["score"], len(clean_df), clean_df, f"{lg_lbl} ({rep['summary']})"))
        except Exception as e:
            diags.append(f"{src_tag}: err ({e})")

    # Si une seule équipe a été trouvée dans les flux partiels, lancer une enquête dédiée sur l'équipe manquante
    if dated_dfs and (not candidates or max(c[2] for c in candidates) < 20):
        pool_partial = _clean_match_df(pd.concat([d[2] for d in dated_dfs], ignore_index=True))
        n_h = _count_team_appearances(pool_partial, home_team)
        n_a = _count_team_appearances(pool_partial, away_team)
        missing_team = away_team if (n_h >= 4 and n_a < 3) else (home_team if (n_a >= 4 and n_h < 3) else "")
        if missing_team:
            for solo_tag, solo_fn in (("OpenFootball/SDB", auto_fetch_sportsdb_df), ("Enquête Web", investigate_web_results_df), ("Presse RSS", fetch_news_results_df)):
                try:
                    solo_raw, solo_lbl = solo_fn(missing_team, missing_team, league_hint=league_hint)
                    solo_clean = _clean_match_df(solo_raw)
                    if not solo_clean.empty:
                        solo_u = unify_team_aliases(solo_clean, home_team, away_team)
                        dated_dfs.append((f"{solo_tag}[{missing_team}]", solo_lbl, _clean_match_df(solo_u if not solo_u.empty else solo_clean)))
                        break
                except Exception:
                    continue

    # Fusion multi-sources pour enrichir le volume de matchs exploitables dans le Labo IA
    if len(dated_dfs) >= 2:
        merged_raw = pd.concat([d[2] for d in dated_dfs], ignore_index=True)
        merged_unified = unify_team_aliases(merged_raw, home_team, away_team)
        merged_df = _clean_match_df(merged_unified if not merged_unified.empty else merged_raw)
        rep_m = audit_match_df(merged_df, home_team=home_team, away_team=away_team, source_name="Fusion Datée")
        if rep_m["valid"]:
            lbl_m = " + ".join(dict.fromkeys(d[0] for d in dated_dfs))
            merged_df.attrs["quality_score"] = rep_m["score"]
            merged_df.attrs["quality_summary"] = rep_m["summary"]
            merged_df.attrs["source"] = f"{lbl_m} • {rep_m['summary']}"
            merged_df.attrs["last_date"] = str(merged_df["Date"].iloc[-1])
            max_single = max((c[2] for c in candidates), default=0)
            prio_m = 5 if len(merged_df) > max_single else _SOURCE_PRIORITY["Fusion Datée"]
            candidates.append((prio_m, rep_m["score"], len(merged_df), merged_df, f"{lbl_m} ({rep_m['summary']})"))

    if candidates:
        candidates.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        _, _, _, best_df, best_lbl = candidates[0]
        save_cached_df(best_df, home_team, away_team, league_hint, best_lbl)
        return best_df, best_lbl

    # Filet de sécurité : si toutes les sources externes échouent, sert le cache de secours (< 7 jours)
    stale_df, stale_lbl = load_cached_df(home_team, away_team, league_hint, max_age_hours=168.0)
    if not stale_df.empty:
        _notify_throttled(
            f"stale_{_norm_key(home_team)}_{_norm_key(away_team)}",
            "Fallback Cache Secours",
            f"Match : *{home_team} vs {away_team}*\nLigue : `{league_hint or 'N/A'}`\nSources live indisponibles, cache < 7j servi.",
            niveau="WARNING",
        )
        return stale_df, stale_lbl

    diag_str = " | ".join(diags) if diags else "Aucune source fiable trouvée"
    _notify_throttled(
        f"fail_{_norm_key(home_team)}_{_norm_key(away_team)}",
        "Échec Collecte Multi-Source",
        f"Match : *{home_team} vs {away_team}*\nLigue : `{league_hint or 'N/A'}`\nDétails :\n`{diag_str[:800]}`",
        niveau="ERROR",
    )
    return pd.DataFrame(), diag_str
