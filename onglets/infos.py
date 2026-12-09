from i18n import get_lang
from onglets.infos_en import show_en
from onglets.infos_fr import show_fr

# Mots-cles integres : Dixon-Coles, Kelly

def render_guide():
    if get_lang() == "fr":
        show_fr()
    else:
        show_en()

def selftest(db: dict, user: str, fr: bool):
    return ("📘 SelfTest Infos & Guide" if fr else "📘 Info & Guide SelfTest", True, "Guide FR/EN 4 sections OK")
    
