import html as html_lib
import re
import unicodedata
from datetime import datetime, timezone

def norm_txt(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", "".join(c for c in s.lower().strip() if c.isalnum() or c == " ")).strip()

def _parse_ics_dt(raw: str) -> datetime | None:
    s = str(raw or "").strip().split(":")[-1]
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})Z?)?$", s)
    if not m:
        return None
    try:
        return datetime(
            int(m.group(1)), int(m.group(2)), int(m.group(3)),
            int(m.group(4) or 12), int(m.group(5) or 0),
            tzinfo=timezone.utc,
        )
    except ValueError:
        return None

def parse_ics_matches(ics_text: str) -> list[dict]:
    if not ics_text or "BEGIN:VEVENT" not in ics_text:
        return []
    unfolded = re.sub(r"\r?\n[ \t]", "", ics_text)
    now_utc = datetime.now(timezone.utc)
    score_pat = re.compile(r"^(.+?)\s+(\d{1,2})\s*[-–]\s*(\d{1,2})\s+(.+)$")
    vs_pat = re.compile(r"^(.+?)\s+(?:vs\.?|-|–)\s+(.+)$", re.I)
    desc_score = re.compile(r"\b(\d{1,2})\s*[-–]\s*(\d{1,2})\b")

    rows = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, re.S):
        dt_m = re.search(r"^DTSTART[^:]*:([^\r\n]+)", block, re.M)
        sum_m = re.search(r"^SUMMARY[^:]*:([^\r\n]+)", block, re.M)
        desc_m = re.search(r"^DESCRIPTION[^:]*:([^\r\n]+)", block, re.M)
        if not dt_m or not sum_m:
            continue
        dt_ev = _parse_ics_dt(dt_m.group(1))
        if not dt_ev or dt_ev > now_utc:
            continue

        summary = re.sub(r"^\[[^\]]+\]\s*", "", sum_m.group(1).replace("\\,", ",").replace("\\;", ";")).strip()
        desc = (desc_m.group(1) if desc_m else "").replace("\\n", " ").strip()

        h_team = a_team = ""
        hg = ag = None
        ms = score_pat.match(summary)
        if ms:
            h_team, hg, ag, a_team = ms.group(1).strip(), int(ms.group(2)), int(ms.group(3)), ms.group(4).strip()
        else:
            mv = vs_pat.match(summary)
            md = desc_score.search(desc)
            if mv and md:
                h_team, a_team = mv.group(1).strip(), mv.group(2).strip()
                hg, ag = int(md.group(1)), int(md.group(2))

        if (
            h_team and a_team and hg is not None and ag is not None
            and hg <= 12 and ag <= 12 and norm_txt(h_team) != norm_txt(a_team)
        ):
            rows.append({
                "Date": dt_ev.strftime("%Y-%m-%d"),
                "HomeTeam": h_team,
                "AwayTeam": a_team,
                "FTHG": hg,
                "FTAG": ag,
                "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
            })
    return rows

def _valid_ymd(y: int, m: int, d: int) -> str:
    try:
        return datetime(y, m, d).strftime("%Y-%m-%d")
    except ValueError:
        return ""

def parse_dated_html_matches(html_pages: list[tuple[str, str]]) -> list[dict]:
    date_iso = re.compile(r"\b(202\d-\d{2}-\d{2})\b")
    date_dmy = re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](202\d)\b")
    # Tiret ou en-dash uniquement (évite ':' des horaires comme 19:30)
    match_pat = re.compile(r"([A-Za-zÀ-ÿ0-9 .'-]{3,32})\s+(\d{1,2})\s*[-–]\s*(\d{1,2})\s+([A-Za-zÀ-ÿ0-9 .'-]{3,32})")
    rows = []

    for _, body in html_pages:
        clean_txt = html_lib.unescape(re.sub(r"<[^>]+>", "\n", body))
        cur_date = ""
        for raw_line in clean_txt.splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                continue
            m_iso = date_iso.search(line)
            if m_iso:
                cur_date = m_iso.group(1)
            else:
                m_dmy = date_dmy.search(line)
                if m_dmy:
                    p1, p2, yr = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
                    cur_date = _valid_ymd(yr, p2, p1) or _valid_ymd(yr, p1, p2)
            if not cur_date:
                continue
            mm = match_pat.search(line)
            if mm:
                ht, hg, ag, at = mm.group(1).strip(), int(mm.group(2)), int(mm.group(3)), mm.group(4).strip()
                if (
                    len(ht) >= 3 and len(at) >= 3 and not ht.isdigit() and not at.isdigit()
                    and hg <= 12 and ag <= 12 and norm_txt(ht) != norm_txt(at)
                ):
                    rows.append({
                        "Date": cur_date,
                        "HomeTeam": ht,
                        "AwayTeam": at,
                        "FTHG": hg,
                        "FTAG": ag,
                        "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
                    })
    return rows
