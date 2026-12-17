import math
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches
from team_aliases import best_team_match

TIER = {
    "FL1": 1, "PL": 1, "PD": 1, "SA": 1, "BL1": 1, "PPL": 1,
    "DED": 1, "BJL": 1, "TSL": 1, "SPL": 1, "GSL": 1, "BSA": 1, "CL": 1,
    "FL2": 2, "ELC": 2, "SD": 2, "SB": 2, "BL2": 2, "EL1": 3,
}

def cup_adj(t1, tn, t2, l1, l2, gap):
    if gap == 0:
        return t1, tn, t2, l1, l2
    f = 1.20 ** abs(gap)
    l1, l2 = (l1 / f, l2 * f) if gap > 0 else (l1 * f, l2 / f)
    p1 = sum((math.exp(-l1) * (l1 ** i) / math.factorial(i)) * (math.exp(-l2) * (l2 ** j) / math.factorial(j)) for i in range(6) for j in range(i))
    pn = sum((math.exp(-l1) * (l1 ** i) / math.factorial(i)) * (math.exp(-l2) * (l2 ** i) / math.factorial(i)) for i in range(6))
    p2 = max(0.01, 1.0 - p1 - pn)
    t1, tn, t2 = t1 * 0.45 + p1 * 55.0, tn * 0.45 + pn * 55.0, t2 * 0.45 + p2 * 55.0
    s = max(1.0, t1 + tn + t2)
    return round(t1 * 100 / s, 1), round(tn * 100 / s, 1), round(t2 * 100 / s, 1), round(l1, 2), round(l2, 2)

def scan_cup_teams(h_raw, a_raw, all_l):
    ordered = []
    cands = [st.session_state.get("a_cup_l1"), st.session_state.get("a_cup_l2"), st.session_state.get("a_lig")]
    flags = {c.split()[0] for c in cands if isinstance(c, str) and c.split()}
    for cand in cands:
        if cand in all_l and cand not in ordered:
            ordered.append(cand)
    for l in all_l:
        if l not in ordered and any(l.startswith(fl) for fl in flags):
            ordered.append(l)
    ordered.extend([l for l in all_l if l not in ordered])

    lig1 = m1 = lig2 = m2 = None
    bar = st.progress(0, text="🔍 Recherche dans les ligues...")
    cache_eqs = {}
    for cut in (0.82, 0.56):
        for idx, lig in enumerate(ordered, 1):
            if cut == 0.82:
                bar.progress(int(idx * 100 / max(1, len(ordered))), text=f"🔍 Scan ({idx}/{len(ordered)}) : {lig}...")
            if lig not in cache_eqs:
                df_l, _ = fetch_matches(CHAMPIONNATS[lig])
                cache_eqs[lig] = sorted(set(df_l["HomeTeam"]).union(df_l["AwayTeam"])) if not df_l.empty else []
            eqs = cache_eqs[lig]
            if not eqs:
                continue
            if h_raw and not m1:
                c1 = best_team_match(h_raw, eqs, cutoff=cut)
                if c1: lig1, m1 = lig, c1
            if a_raw and not m2:
                c2 = best_team_match(a_raw, eqs, cutoff=cut)
                if c2: lig2, m2 = lig, c2
            if (not h_raw or m1) and (not a_raw or m2):
                break
        if (not h_raw or m1) and (not a_raw or m2):
            break
    bar.empty()
    return lig1, m1, lig2, m2

def find_cup_exact_then_fuzzy(h_raw, a_raw, all_l):
    lig1 = m1 = lig2 = m2 = None
    h_low, a_low = h_raw.strip().lower(), a_raw.strip().lower()
    for lig in all_l:
        df_l, _ = fetch_matches(CHAMPIONNATS[lig])
        if df_l.empty:
            continue
        eqs = sorted(set(df_l["HomeTeam"]).union(df_l["AwayTeam"]))
        if h_low and not m1:
            ex1 = next((e for e in eqs if e.lower() == h_low), None)
            if ex1: lig1, m1 = lig, ex1
        if a_low and not m2:
            ex2 = next((e for e in eqs if e.lower() == a_low), None)
            if ex2: lig2, m2 = lig, ex2
        if (not h_raw or m1) and (not a_raw or m2):
            return lig1, m1, lig2, m2
    fl1, fm1, fl2, fm2 = scan_cup_teams(h_raw if not m1 else "", a_raw if not m2 else "", all_l)
    return (lig1 or fl1), (m1 or fm1), (lig2 or fl2), (m2 or fm2)
                    
