import os, importlib, pkgutil, inspect
from check_integrity_rules import CORE_MODULES, INTEGRITY_RULES

def check_files_and_modules(fr: bool) -> list:
    skip_tabs = ("infos_fr", "infos_en", "ana_cup_view", "panier_combo")
    broken, loaded = [], 0
    for _, mn, _ in pkgutil.iter_modules(["onglets"]):
        if mn in skip_tabs:
            continue
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            importlib.reload(mod)
            if any(k.startswith("render_") for k, _ in inspect.getmembers(mod, inspect.isfunction)):
                loaded += 1
            else:
                broken.append(f"{mn} (sans render_)")
        except Exception as e:
            broken.append(f"{mn}: {e}")

    for em in CORE_MODULES:
        try:
            importlib.reload(importlib.import_module(em))
        except Exception as e:
            broken.append(f"{em}: {e}")

    issues = []
    for path, markers in INTEGRITY_RULES:
        if not os.path.exists(path):
            issues.append(f"{path} manquant")
            continue
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        miss = [m for m in markers if m not in txt]
        if miss:
            issues.append(f"{path} coupé ({', '.join(miss)})")

    return [
        ("🧩 Onglets & Modules" if fr else "🧩 Tabs & Modules", not broken, f"{loaded} onglets + {len(CORE_MODULES)} modules OK" if not broken else ", ".join(broken)),
        ("✂️ Intégrité des fichiers" if fr else "✂️ File Integrity", not issues, f"{len(INTEGRITY_RULES)} fichiers complets" if not issues else " | ".join(issues)),
    ]
