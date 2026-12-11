import streamlit as st

def inject_analyse_css():
    st.markdown("""
    <style>
    div[data-testid="stHorizontalBlock"] div[data-testid="stExpander"] details summary {
        height: 46px !important;
        min-height: 46px !important;
        max-height: 46px !important;
        display: flex !important;
        align-items: center !important;
        white-space: nowrap !important;
        overflow: hidden !important;
    }
    div[data-testid="stHorizontalBlock"] div[data-testid="stExpander"] details summary p {
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        margin: 0 !important;
        font-size: 0.92rem !important;
    }

    /* Centrage du bouton "Choisir une image" dans l'encart */
    [data-testid="stFileUploaderDropzone"] {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        padding: 1.25rem 1rem !important;
    }
    [data-testid="stFileUploaderDropzone"] > div,
    [data-testid="stFileUploaderDropzone"] section {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        width: 100% !important;
    }
    [data-testid="stFileUploaderDropzone"] button {
        margin: 0 auto !important;
    }
    </style>
    """, unsafe_allow_html=True)
    
