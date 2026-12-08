import streamlit as st

def apply_theme(accent_color: str = "#2563EB"):
    st.markdown(f"""
    <style>
        @import url('https://googleapis.com');

        /* 1. Police globale unique */
        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', sans-serif !important;
            --accent: {accent_color};
        }}

        /* 2. Échelle typographique fixe (4 niveaux) */
        .app-title {{
            font-size: 1.45rem;
            font-weight: 700;
            line-height: 1.2;
            margin-bottom: 0.25rem;
        }}
        .app-subtitle {{
            font-size: 0.9rem;
            opacity: 0.75;
            margin-bottom: 1rem;
        }}
        .card-title {{
            font-size: 1.05rem;
            font-weight: 600;
            margin-bottom: 0.5rem;
        }}

        /* 3. Gabarit unique pour toutes les fenêtres (st.container(border=True)) */
        [data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 12px !important;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-top: 3px solid var(--accent) !important;
            background-color: rgba(255, 255, 255, 0.02) !important;
            padding: 0.5rem !important;
        }}

        /* 4. Bouton principal calé sur la couleur de l'onglet */
        button[kind="primary"] {{
            background-color: var(--accent) !important;
            border: none !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }}

        /* 5. Espace de sécurité en bas pour mobile */
        .block-container {{
            padding-bottom: 5rem !important;
        }}
    </style>
    """, unsafe_allow_html=True)

def page_header(icon: str, title: str, subtitle: str):
    st.markdown(f'<div class="app-title">{icon} {title}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="app-subtitle">{subtitle}</div>', unsafe_allow_html=True)
  
