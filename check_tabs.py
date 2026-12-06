import pkgutil, importlib, inspect
from contextlib import ExitStack
from unittest.mock import patch
import streamlit as st
import database
from i18n import get_lang

class _DummyCtx:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __getattr__(self, _): return lambda *a, **k: None

def _dummy_cols(spec, **kw):
    n = spec if isinstance(spec, int) else len(spec)
    return [_DummyCtx() for _ in range(max(1, n))]

def _dummy_tabs(labels, **kw):
    return [_DummyCtx() for _ in labels]

def run_all_tabs_dryrun(user: str, fr: bool) -> tuple:
    tested, errors = [], []
    noop = lambda *a, **k: None
    ui_mocks = {
        "write": noop, "markdown": noop, "caption": noop, "text": noop, "code": noop,
        "subheader": noop, "header": noop, "title": noop, "divider": noop,
        "info": noop, "success": noop, "warning": noop, "error": noop,
        "metric": noop, "dataframe": noop, "table": noop, "json": noop,
        "plotly_chart": noop, "line_chart": noop, "bar_chart": noop, "area_chart": noop,
        "button": lambda *a, **k: False, "link_button": noop, "download_button": lambda *a, **k: False,
        "form_submit_button": lambda *a, **k: False,
        "checkbox": lambda *a, **k: bool(k.get("value", False)),
        "toggle": lambda *a, **k: bool(k.get("value", False)),
        "text_input": lambda *a, **k: str(k.get("value", "")),
        "text_area": lambda *a, **k: str(k.get("value", "")),
        "number_input": lambda *a, **k: k.get("value") if k.get("value") is not None else float(k.get("min_value", 1.0)),
        "selectbox": lambda l, opts, *a, **k: (list(opts)[0] if list(opts) else ""),
        "multiselect": lambda l, opts, *a, **k: list(k.get("default", [])),
        "radio": lambda l, opts, *a, **k: (list(opts)[0] if list(opts) else ""),
        "slider": lambda l, mn=0, mx=10, val=None, *a, **k: (val if val is not None else mn),
        "file_uploader": lambda *a, **k: None,
        "columns": _dummy_cols, "tabs": _dummy_tabs,
        "expander": lambda *a, **k: _DummyCtx(), "container": lambda *a, **k: _DummyCtx(),
        "form": lambda *a, **k: _DummyCtx(), "spinner": lambda *a, **k: _DummyCtx(),
        "empty": lambda *a, **k: _DummyCtx(),
        "progress": lambda *a, **k: _DummyCtx(),
        "rerun": noop, "stop": noop, "balloons": noop, "snow": noop,
    }

    with ExitStack() as stack:
        stack.enter_context(patch.object(database, "save_db", noop))
        for attr, fn in ui_mocks.items():
            if hasattr(st, attr):
                stack.enter_context(patch.object(st, attr, fn))
        for _, mn, _ in sorted(pkgutil.iter_modules(["onglets"])):
            if mn == "bt_core": continue
            try:
                mod = importlib.reload(importlib.import_module(f"onglets.{mn}"))
                r_fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
                if not r_fn:
                    errors.append(f"{mn}: sans render_"); continue
                r_fn({"user": user, "is_pro": True}, 20.0)
                tested.append(mn)
            except Exception as e:
                errors.append(f"{mn} ({type(e).__name__}: {e})")

    ok = (len(errors) == 0 and len(tested) >= 8)
    detail = f"{len(tested)} onglets exécutés sans erreur ({', '.join(tested)})" if ok else " | ".join(errors)
    return ("🧪 Exécution réelle des 9 onglets" if fr else "🧪 Live Dry-Run of All 9 Tabs", ok, detail)
  
