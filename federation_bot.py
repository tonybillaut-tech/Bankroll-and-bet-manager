import requests
import pandas as pd
import streamlit as st
from autonomous_critic import load_learned, save_learned, validate_candidate_df
from espn_league_bot import fetch_espn_league_df
from federation_discovery import discover_candidate_domains, crawl_official_feeds
from federation_parse import parse_ics_matches, parse_dated_html_matches

_HDRS = {"User-Agent": "SmartStake-FederationBot/3.1"}

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_federation_official_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    # 0. Vérification de la mémoire auto-apprise
    learned = load_learned(home_team, away_team)
    if learned.get("ics_url"):
        try:
            ri = requests.get(learned["ics_url"], headers=_HDRS, timeout=9)
            if ri.status_code == 200:
                ok, df_c = validate_candidate_df(pd.DataFrame(parse_ics_matches(ri.text)), home_team, away_team, "Mémoire Officielle", learned.get("label", ""))
                if ok:
                    return df_c, learned.get("label", "")
        except Exception:
            pass

    # 1. Source ESPN avec jugement critique
    df_espn, espn_lbl = fetch_espn_league_df(league_hint, home_team, away_team)
    ok_espn, valid_espn = validate_candidate_df(df_espn, home_team, away_team, "Flux Officiel ESPN", espn_lbl)
    if ok_espn:
        return valid_espn, espn_lbl

    # 2. Découverte multi-sites officiels & audit de chaque flux
    for site_url, fed_label in discover_candidate_domains(league_hint, home_team, away_team):
        ics_urls, html_pages = crawl_official_feeds(site_url)
        for i_url in ics_urls:
            try:
                ri = requests.get(i_url, headers=_HDRS, timeout=10)
                if ri.status_code == 200:
                    ok_ics, valid_ics = validate_candidate_df(pd.DataFrame(parse_ics_matches(ri.text)), home_team, away_team, "Portail Officiel ICS", fed_label)
                    if ok_ics:
                        save_learned(home_team, away_team, {"ics_url": i_url, "label": fed_label})
                        return valid_ics, fed_label
            except Exception:
                continue

        if html_pages:
            ok_html, valid_html = validate_candidate_df(pd.DataFrame(parse_dated_html_matches(html_pages)), home_team, away_team, "Portail Officiel Web", fed_label)
            if ok_html:
                return valid_html, fed_label

    return pd.DataFrame(), espn_lbl
