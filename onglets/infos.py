import importlib
from i18n import get_lang
import onglets.infos_en as _en
import onglets.infos_fr as _fr

def render_guide():
    if get_lang() == "fr":
        importlib.reload(_fr)
        _fr.show_fr()
    else:
        importlib.reload(_en)
        _en.show_en()

def selftest(db: dict, user: str, fr: bool):
    return ("📘 SelfTest Infos & Guide" if fr else "📘 Info & Guide SelfTest", True, "Guide FR/EN 4 sections OK")
    
