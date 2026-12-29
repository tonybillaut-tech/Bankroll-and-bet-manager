from espn_leagues_catalog import _ESPN_LEAGUES
from espn_league_bot import _parse_schedule_events

def check_files_and_modules(fr: bool = True) -> list[tuple[str, bool, str]]:
    title = "Catalogue & Flux Officiel ESPN" if fr else "ESPN Official Catalog & Feed"
    try:
        rows, seen = [], set()
        sample_ev = [{
            "id": "999001",
            "date": "2026-12-19T08:30Z",
            "competitions": [{
                "status": {"type": {"completed": True}},
                "competitors": [
                    {"homeAway": "home", "team": {"displayName": "Brisbane Roar"}, "score": {"value": 2.0}},
                    {"homeAway": "away", "team": {"displayName": "Perth Glory"}, "score": {"value": 1.0}},
                ],
            }],
        }]
        _parse_schedule_events(sample_ev, rows, seen)
        ok = len(_ESPN_LEAGUES) >= 50 and len(rows) == 1 and rows[0]["FTR"] == "H"
        detail = f"{len(_ESPN_LEAGUES)} championnats actifs" if fr else f"{len(_ESPN_LEAGUES)} active leagues"
        return [(title, ok, detail)]
    except Exception as e:
        return [(title, False, f"{type(e).__name__}: {e}")]
