import pandas as pd
from clv_tracker import compute_clv, enrich_ledger_with_clv, summarize_engine_clv
from bt_clv_helpers import get_clv_summary_from_meta, resolve_clv_badge


def check_files_and_modules(fr: bool = True) -> list[tuple[str, bool, str]]:
    try:
        # 1. Test unitaire CLV (cote prise 2.40 vs clôture juste sans marge ~2.20)
        res = compute_clv(odds_taken=2.40, side="1", close_c1=2.10, close_cn=3.40, close_c2=3.60)
        ok_calc = res["clv_pct"] is not None and res["clv_pct"] > 0 and res["beat_close"] is True

        # 2. Test d'appariement flou (PSG -> Paris SG) + agrégation
        ledger = [{"home": "PSG", "away": "OM", "cote": 1.95, "pronostic": "1", "moteur": "V7 Apex"}]
        df_mock = pd.DataFrame([{"HomeTeam": "Paris SG", "AwayTeam": "Marseille", "B365H": 1.75, "B365D": 3.80, "B365A": 4.50}])
        enriched = enrich_ledger_with_clv(ledger, df_mock)
        summary = summarize_engine_clv(enriched)
        badge = resolve_clv_badge("🧪 V7", get_clv_summary_from_meta({"_clv_summary": summary}))

        ok_all = ok_calc and ("CLV +" in badge) and ("CLV +0.0%" not in badge)
        title = "Module CLV & Appariement" if fr else "CLV Module & Matching"
        detail = f"Calcul & badge opérationnels ({badge})" if ok_all else f"Anomalie test CLV ({res} / {badge})"
        return [(title, ok_all, detail)]
    except Exception as e:
        title = "Module CLV & Appariement" if fr else "CLV Module & Matching"
        return [(title, False, f"{type(e).__name__}: {e}")]

