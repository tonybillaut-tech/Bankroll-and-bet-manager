from clv_tracker import format_clv_badge, summarize_engine_clv

_ENGINE_ALIASES = {
    "🧪 V7": ("V7 Apex", "V7", "v7", "Apex"),
    "🦖 V5": ("V5 Darwin", "V5", "v5", "Darwin"),
    "🤖 V4": ("V4 Méta", "V4 Meta", "V4", "v4"),
    "🎯 Tv2": ("Tony v2", "Tv2", "tv2", "Tony V2"),
}


def get_clv_summary_from_meta(meta: dict) -> dict:
    """Récupère le résumé CLV précalculé ou le recalcule à la volée depuis le ledger."""
    if not isinstance(meta, dict):
        return {}
    clv_summary = meta.get("_clv_summary")
    if isinstance(clv_summary, dict) and clv_summary:
        return clv_summary
    ledger = meta.get("_forward_ledger")
    if isinstance(ledger, list) and ledger:
        return summarize_engine_clv(ledger)
    return {}


def resolve_clv_badge(model_label: str, clv_summary: dict) -> str:
    """Associe un libellé de modèle du podium à son badge CLV."""
    if not isinstance(clv_summary, dict) or not clv_summary:
        return "CLV —"
    candidates = _ENGINE_ALIASES.get(model_label, (model_label,))
    for cand in candidates:
        if cand in clv_summary:
            return format_clv_badge(cand, clv_summary)
    low_cands = {c.lower() for c in candidates}
    for k in clv_summary:
        if str(k).strip().lower() in low_cands:
            return format_clv_badge(k, clv_summary)
    return "CLV —"
