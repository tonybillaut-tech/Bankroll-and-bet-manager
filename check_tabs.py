import pkgutil, importlib, inspect, traceback
from contextlib import ExitStack
from unittest.mock import patch
import streamlit as st
import streamlit.components.v1 as components
import database
from moteur import CHAMPIONNATS

class _DummyCtx:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __getattr__(self, _): return lambda *a, **k: None

def _dummy_cols(spec, **kw):
    n = spec if isinstance(spec, int) else len(spec)
    return [_DummyCtx() for _ in range(max(1, n))]

def _dummy_tabs(labels, **kw):
    return [_DummyCtx() for _ in labels]

def _call_render_fn(r_fn, db: dict, user: str):
    sig = inspect.signature(r_fn)
    params = list(sig.parameters.values())
    if any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params):
        r_fn({"user": user, "is_pro": True}, 20.0); return
    req = [p for p in params if p.default is inspect.Parameter.empty]
    if not req: r_fn()
    elif len(req) == 3: r_fn(db, user, 20.0)
    else:
        pool = {"db": db, "user": user, "uid": user, "capital_actuel": 20.0, "cap": 20.0, "is_pro": True}
        r_fn(*[pool.get(p.name, 20.0) for p in req])

def run_all_tabs_dryrun(user: str, fr: bool) -> tuple:
    tested, errors = [], []
    noop = lambda *a, **k: None
    first_lig = next(iter(CHAMPIONNATS.keys()))
    try:
        from app import SKIP_MODS
    except Exception:
        SKIP_MODS = {"bt_core", "infos_fr", "infos_en", "ana_cup_view"}

    for k in [k for k, v in st.session_state.items() if v is None]:
        del st.session_state[k]
    for kl in ("a_lig", "bt_lig", "cup_l1", "cup_l2"):
        if not st.session_state.get(kl): st.session_state[kl] = first_lig

    def pick_first(opts=None, *a, **k):
        raw = opts if opts is not None else (k.get("options") or [])
        seq = [x for x in list(raw) if x is not None]
        if not seq: return first_lig
        return seq[min(max(0, int(k.get("index") or 0)), len(seq) - 1)]

    ui_mocks = {
        "write": noop, "markdown": noop, "caption": noop, "text": noop, "code": noop, "toast": noop,
        "subheader": noop, "header": noop, "title": noop, "divider": noop,
        "info": noop, "success": noop, "warning": noop, "error": noop,
        "metric": noop, "dataframe": noop, "table": noop, "json": noop, "data_editor": lambda d, *a, **k: d,
        "plotly_chart": noop, "line_chart": noop, "bar_chart": noop, "area_chart": noop,
        "button": lambda *a, **k: False, "link_button": noop, "download_button": lambda *a, **k: False,
        "form_submit_button": lambda *a, **k: False,
        "checkbox": lambda *a, **k: bool(k.get("value", False)), "toggle": lambda *a, **k: bool(k.get("value", False)),
        "text_input": lambda *a, **k: str(k.get("value", "")), "text_area": lambda *a, **k: str(k.get("value", "")),
        "number_input": lambda *a, **k: k.get("value") if k.get("value") is not None else float(k.get("min_value", 1.0)),
        "selectbox": lambda l="", opts=None, *a, **k: pick_first(opts, **k),
        "multiselect": lambda l="", opts=None, *a, **k: list(k.get("default", [])),
        "radio": lambda l="", opts=None, *a, **k: pick_first(opts, **k),
        "pills": lambda l="", opts=None, *a, **k: pick_first(opts, **k),
        "segmented_control": lambda l="", opts=None, *a, **k: pick_first(opts, **k),
        "slider": lambda l="", mn=0, mx=10, val=None, *a, **k: (val if val is not None else mn),
        "file_uploader": lambda *a, **k: None, "columns": _dummy_cols, "tabs": _dummy_tabs,
        "expander": lambda *a, **k: _DummyCtx(), "container": lambda *a, **k: _DummyCtx(),
        "popover": lambda *a, **k: _DummyCtx(), "status": lambda *a, **k: _DummyCtx(),
        "form": lambda *a, **k: _DummyCtx(), "spinner": lambda *a, **k: _DummyCtx(),
        "empty": lambda *a, **k: _DummyCtx(), "progress": lambda *a, **k: _DummyCtx(),
        "rerun": noop, "stop": noop, "balloons": noop, "snow": noop,
    }
    db_snap = database.load_db() or {}
    with ExitStack() as stack:
        stack.enter_context(patch.object(database, "save_db", noop))
        stack.enter_context(patch.object(components, "html", noop))
        for attr, fn in ui_mocks.items():
            if hasattr(st, attr): stack.enter_context(patch.object(st, attr, fn))
        for _, mn, _ in sorted(pkgutil.iter_modules(["onglets"])):
            if mn in SKIP_MODS: continue
            try:
                mod = importlib.reload(importlib.import_module(f"onglets.{mn}"))
                local_fns = {k: v for k, v in inspect.getmembers(mod, inspect.isfunction) if v.__module__ == mod.__name__ and k.startswith("render_")}
                r_fn = local_fns.get(f"render_{mn}") or next(iter(local_fns.values()), None)
                if not r_fn: errors.append(f"{mn}: sans render_"); continue
                _call_render_fn(r_fn, db_snap, user)
                tested.append(mn)
            except Exception as e:
                tb = traceback.extract_tb(e.__traceback__)[-1]
                errors.append(f"{mn} L{tb.lineno} [{tb.line}] ({type(e).__name__}: {e})")

    ok = (len(errors) == 0 and len(tested) >= 8)
    detail = f"{len(tested)} onglets exécutés sans erreur ({', '.join(tested)})" if ok else " | ".join(errors)
    return (f"🧪 Exécution réelle des {len(tested)} onglets" if fr else f"🧪 Live Dry-Run of All {len(tested)} Tabs", ok, detail)
