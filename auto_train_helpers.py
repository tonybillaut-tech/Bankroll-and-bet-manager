from apex import eval_apex_on_df
from genesis_core import _eval_single_genome
from moteur import calc_v2, calc_v3_dixon_coles
from sim_utils import is_better
from sizing import COTE_MAX, COTE_MIN, PROB_MIN_PCT
from tony_v1 import calc_tony_v1

GRILLE_V4 = [
    (0.2, 0.70),
    (0.5, 0.50),
    (0.5, 0.80),
    (1.0, 0.70),
    (1.0, 0.90),
    (2.0, 0.85),
]
MIN_NEW_MATCHES = 4


def _clamp_roi(val: float, lo: float = -100.0, hi: float = 250.0) -> float:
    try:
        v = float(val)
        if v != v:  # NaN
            return 0.0
        return round(max(lo, min(hi, v)), 1)
    except Exception:
        return 0.0


def match_sig(row) -> str:
    return f"{str(row.get('Date', ''))[:10]}|{str(row.get('HomeTeam', '')).strip()}|{str(row.get('AwayTeam', '')).strip()}"


def get_unseen_split(df, old: dict) -> tuple[int, int, str]:
    latest_sig = match_sig(df.iloc[-1])
    last_sig = str(old.get("last_trained_sig") or "").strip()
    if not last_sig:
        split_idx = max(65, int(len(df) * 0.70))
        return split_idx, len(df) - split_idx, latest_sig
    found_idx = next(
        (i for i in range(len(df) - 1, -1, -1) if match_sig(df.iloc[i]) == last_sig),
        -1,
    )
    if found_idx == -1:
        split_idx = max(65, int(len(df) * 0.70))
        return split_idx, len(df) - split_idx, latest_sig
    return max(65, found_idx + 1), (len(df) - 1) - found_idx, latest_sig


def eval_static_oos(df, start_idx: int, kind: str) -> tuple[int, float]:
    has_odds = {"B365H", "B365D", "B365A"}.issubset(df.columns)
    cap, mise_tot, paris = 100.0, 0.0, 0
    for i in range(start_idx, len(df)):
        row = df.iloc[i]
        ftr = row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (
            (float(row["B365H"]), float(row["B365D"]), float(row["B365A"]))
            if has_odds
            else (2.25, 3.30, 3.10)
        )
        sub = df.iloc[:i]
        if kind == "v2":
            t1, tn, t2 = calc_v2(sub, row["HomeTeam"], row["AwayTeam"])[:3]
        elif kind == "v3":
            t1, tn, t2 = calc_v3_dixon_coles(
                sub.tail(120), row["HomeTeam"], row["AwayTeam"]
            )[:3]
        else:
            tv = calc_tony_v1(
                sub, row["HomeTeam"], row["AwayTeam"], c1=c1_o, cn=cn_o, c2=c2_o
            )
            t1, tn, t2 = tv["p1"] * 100.0, tv["pn"] * 100.0, tv["p2"] * 100.0
        tot = max(1.0, t1 + tn + t2)
        side, top_p, c_th, c_re = max(
            [
                ("H", t1, tot / max(1.0, t1), c1_o),
                ("D", tn, tot / max(1.0, tn), cn_o),
                ("A", t2, tot / max(1.0, t2), c2_o),
            ],
            key=lambda x: x[1],
        )
        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_s = max(1.01, c_re)
            m = min(cap, ((cap / 20.0) / (cr_s - 1.0)) * (c_th / cr_s))
            paris += 1
            mise_tot += m
            cap += m * (cr_s - 1.0) if ftr == side else -m
    return paris, (
        _clamp_roi(((cap - 100.0) / max(1.0, mise_tot)) * 100.0)
        if paris > 0
        else 0.0
    )


def pick_rec(
    fd,
    old,
    k_rec,
    k_g,
    k_r,
    k_p,
    new_g,
    new_r,
    new_p,
    rec_inc,
    deltas,
    is_list=False,
    extra_ok=True,
):
    clean_new_r = _clamp_roi(new_r)
    clean_new_p = max(0, int(new_p))
    has_old = bool(old.get(k_g))

    if not extra_ok:
        if has_old:
            fg = old.get(k_g)
            fr = _clamp_roi(old.get(k_r, 0.0))
            fp = max(0, int(old.get(k_p, 0)))
        else:
            # Génération 0 : candidat rejeté par A -> mise en veille propre à 0.0%
            fg = (
                [round(float(x), 4) for x in new_g]
                if is_list
                else (list(new_g) if isinstance(new_g, tuple) else new_g)
            )
            fr, fp = 0.0, 0
    elif has_old and not is_better(
        clean_new_r, clean_new_p, _clamp_roi(old.get(k_r, 0.0)), old.get(k_p), True
    ):
        fg = old.get(k_g)
        fr = _clamp_roi(old.get(k_r, clean_new_r))
        fp = max(0, int(old.get(k_p, clean_new_p)))
    else:
        fg = (
            [round(float(x), 4) for x in new_g]
            if is_list
            else (list(new_g) if isinstance(new_g, tuple) else new_g)
        )
        fr, fp = clean_new_r, clean_new_p
        rec_inc[k_rec] = 1

    if k_r in old and round(fr - _clamp_roi(old[k_r]), 1) != 0:
        deltas[k_rec] = (
            round(fr - _clamp_roi(old[k_r]), 1),
            fd,
            fp - int(old.get(k_p, fp)),
        )
    return fg, fr, fp


def check_polyvalence(
    fd, genes, local_roi, ref_datasets: dict, min_bets_a: int = 10
) -> tuple[bool, float]:
    others = [ds for k, ds in (ref_datasets or {}).items() if k != fd]
    if not others:
        return True, _clamp_roi(local_roi)

    poly_w = float(genes[12]) if len(genes) >= 13 else 0.35
    cross_rois, cross_bets, active_leagues = [], 0, 0

    for f, t, o in others[:5]:
        p_a, r_a = _eval_single_genome(genes, f, t, o)[:2]
        if int(p_a) >= 1:
            # Bornage par ligue [-50%, +60%] aligné sur auto_train_aba.py
            r_bounded = _clamp_roi(r_a, lo=-50.0, hi=60.0)
            cross_rois.append(r_bounded * int(p_a))
            cross_bets += int(p_a)
            active_leagues += 1

    if active_leagues < min(2, len(others[:5])) or cross_bets < min_bets_a:
        return False, 0.0

    avg_cross = sum(cross_rois) / cross_bets
    if avg_cross < -3.0:
        return False, round(avg_cross, 1)

    blended_ok = ((1.0 - poly_w) * _clamp_roi(local_roi) + poly_w * avg_cross) > 0.0
    return blended_ok, round(avg_cross, 1)


def check_v7_polyvalence(
    fd, cfg: dict, local_roi: float, ref_dfs: dict, min_bets_a: int = 10
) -> tuple[bool, float]:
    others = [
        df_r
        for k, df_r in (ref_dfs or {}).items()
        if k != fd and df_r is not None and len(df_r) >= 65
    ]
    if not others:
        return True, _clamp_roi(local_roi)

    weighted_sum, total_bets, active_leagues = 0.0, 0, 0

    for df_r in others[:5]:
        sp_a = max(45, int(len(df_r) * 0.65))
        df_oos_a = df_r.iloc[max(0, sp_a - 30) :].reset_index(drop=True)
        r_a, p_a = eval_apex_on_df(cfg, df_oos_a)
        if int(p_a) >= 1:
            r_bounded = _clamp_roi(r_a, lo=-50.0, hi=60.0)
            weighted_sum += r_bounded * int(p_a)
            total_bets += int(p_a)
            active_leagues += 1

    if active_leagues < min(2, len(others)) or total_bets < min_bets_a:
        return False, 0.0

    avg_cross = weighted_sum / total_bets
    if avg_cross < -3.0:
        return False, round(avg_cross, 1)

    blended_ok = (0.55 * _clamp_roi(local_roi) + 0.45 * avg_cross) > 0.0
    return blended_ok, round(avg_cross, 1)

