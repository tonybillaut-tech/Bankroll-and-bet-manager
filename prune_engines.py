import pathlib
import re

ARCHIVED_ENGINES = {"V2", "V3", "V6", "V8", "V9", "Tv1"}
ACTIVE_ENGINES = ["V4", "V5", "V7", "Tv2"]

TARGET_FILES = [
    "train_v4.py",
    "auto_train_league.py",
    "auto_train_aba.py",
    "algo_studio_engines.py",
    "ana_view.py",
    "ana_wizard.py",
    "bt_top10.py",
]

def audit_engine_references():
    pattern = re.compile(r'\b(' + '|'.join(ARCHIVED_ENGINES) + r')\b')
    print(f"=== AUDIT DES MOTEURS À ARCHIVER : {sorted(ARCHIVED_ENGINES)} ===\n")

    for fname in TARGET_FILES:
        path = pathlib.Path(fname)
        if not path.exists():
            print(f"[SKIP] {fname} introuvable dans le répertoire courant.")
            continue

        lines = path.read_text(encoding="utf-8").splitlines()
        matches = []
        for idx, line in enumerate(lines, start=1):
            if "_custom_algos_" in line or "_forward_ledger" in line:
                continue
            found = pattern.findall(line)
            if found:
                matches.append((idx, sorted(set(found)), line.strip()))

        print(f"📄 {fname} ({len(matches)} référence(s) active(s)) :")
        for line_no, engines, content in matches[:15]:
            print(f"   L{line_no:03d} [{', '.join(engines)}]: {content[:90]}")
        if len(matches) > 15:
            print(f"   ... (+ {len(matches) - 15} autres lignes)")
        print()

if __name__ == "__main__":
    audit_engine_references()
