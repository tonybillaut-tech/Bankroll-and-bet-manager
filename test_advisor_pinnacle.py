from advisor_context import build_advisor_context
from advisor_ui import _render_advisor_html_box

# 1. Jeu de données simulé avec Fair Odds Pinnacle, CLV Pinnacle et Steam Move
mock_ud = {
    "capital_depart": 100.0,
    "custom_algos": {"Amy_v4": {}},
    "paris": [
        # Sélection dans le panier avec Steam Move détecté
        {
            "Match": "Olympique de Marseille vs RC Lens",
            "Pronostic": "1",
            "Cote": 2.15,
            "Proba": 52.0,
            "Statut": "🛒 Panier",
            "Date": "01/01/2099",
            "Heure": "21:00",
            "Mise (€)": 2.00,
            "pinnacle_fair_odd": 1.98,
            "pinnacle_clv_percent": 8.59,
            "steam_move_pct": -5.4,
            "steam_move_alert": True,
        },
        # Pari en cours avec Fair Odd Pinnacle sans Steam Move
        {
            "Match": "Arsenal vs Liverpool",
            "Pronostic": "N",
            "Cote": 3.60,
            "Statut": "⏳ En cours",
            "Mise (€)": 1.50,
            "pinnacle_fair_odd": 3.48,
            "pinnacle_clv_percent": 3.45,
            "steam_move_alert": False,
        },
        # Historique réglé pour vérifier le calcul des moyennes CLV Betclic vs Pinnacle
        {
            "Match": "Real Madrid vs Sevilla",
            "Pronostic": "1",
            "Cote": 1.65,
            "Statut": "✅ Gagné",
            "Moteur": "V7 Symbolic",
            "Mise (€)": 2.00,
            "clv_percent": 4.2,
            "pinnacle_clv_percent": 2.8,
        },
    ],
}

# 2. Génération du contexte envoyé à Gemini
ctx = build_advisor_context(mock_ud, cap_actuel=101.30, active_tab="Panier", fr=True)
print("=== CONTEXTE GÉNÉRÉ POUR GEMINI ===")
print(ctx)

# 3. Assertions de contrôle strictes
assert "PinFair 1.98 CLV +8.6%" in ctx, "Erreur formatage PinFair panier"
assert "⚡STEAM -5.4%" in ctx, "Erreur détection Steam Move"
assert "CLV Betclic +4.2%, CLV Pin +2.8%" in ctx, "Erreur agrégation CLV moteur"

# 4. Vérification anti-KaTeX du rendu HTML
sample_reply = "- **OM vs Lens** : Cote 2.15€ vs PinFair 1.98€ (CLV +8.6% ⚡STEAM). Mise conseillée : 2.00€."
html_out = _render_advisor_html_box(sample_reply)
assert "$" not in html_out and "<strong>OM vs Lens</strong>" in html_out, "Erreur rendu HTML"

print("\n✅ TOUS LES TESTS DE VALIDATION SONT PASSÉS AVEC SUCCÈS !")
