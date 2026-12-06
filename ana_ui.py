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
    </style>
    """, unsafe_allow_html=True)
    
