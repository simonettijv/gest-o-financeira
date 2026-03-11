import streamlit as st
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from database import init_database

st.set_page_config(
    page_title="Gestão Financeira Empresarial",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_database()

st.markdown(
    """
<style>
    [data-testid="stSidebar"] {
        background-color: #1a2b3c;
    }
    [data-testid="stSidebar"] .stButton > button {
        width: 100%;
        background-color: transparent;
        color: #cdd6e0 !important;
        border: none;
        text-align: left;
        padding: 0.45rem 0.75rem;
        font-size: 0.92rem;
        border-radius: 6px;
        margin-bottom: 2px;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background-color: #2eb6a0 !important;
        color: white !important;
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background-color: #2eb6a0 !important;
        color: white !important;
        font-weight: 600;
    }
    .card-teal   { background:#2eb6a0; color:white; border-radius:10px; padding:1.1rem 1.4rem; }
    .card-blue   { background:#3498db; color:white; border-radius:10px; padding:1.1rem 1.4rem; }
    .card-orange { background:#e67e22; color:white; border-radius:10px; padding:1.1rem 1.4rem; }
    .card-red    { background:#e74c3c; color:white; border-radius:10px; padding:1.1rem 1.4rem; }
    .card-green  { background:#27ae60; color:white; border-radius:10px; padding:1.1rem 1.4rem; }
    .card-purple { background:#8e44ad; color:white; border-radius:10px; padding:1.1rem 1.4rem; }
    .card-label  { font-size:0.78rem; opacity:0.88; text-transform:uppercase; letter-spacing:0.05em; }
    .card-value  { font-size:1.45rem; font-weight:700; margin-top:4px; }
    .card-sub    { font-size:0.78rem; opacity:0.80; margin-top:2px; }
    .section-title {
        font-size:1.1rem; font-weight:700; color:#1a2b3c;
        border-left:4px solid #2eb6a0; padding-left:10px; margin:1.2rem 0 0.8rem;
    }
    div[data-testid="stDataFrame"] table { font-size: 0.85rem; }
    .stTabs [data-baseweb="tab-list"] { gap: 6px; }
    .stTabs [data-baseweb="tab"] { border-radius: 6px 6px 0 0; }
</style>
""",
    unsafe_allow_html=True,
)

PAGES = {
    "📊 Dashboard": "Dashboard",
    "🧠 Inteligência do Negócio": "Inteligencia",
    "📋 DRE": "DRE",
    "💧 Fluxo de Caixa": "FluxoCaixa",
    "🏦 Conciliação Bancária": "Conciliacao",
    "� Importar Extrato (OFX)": "ImportarExtrato",
    "�📝 Lançamentos": "Lancamentos",
    "🎯 Orçamento": "Orcamento",
    "⚙️ Cadastros": "Cadastros",
}

if "page" not in st.session_state:
    st.session_state.page = "Dashboard"

with st.sidebar:
    st.markdown(
        "<h2 style='color:#2eb6a0; margin-bottom:0; font-size:1.2rem;'>📊 Gestão Financeira</h2>"
        "<p style='color:#8fa8c0; font-size:0.75rem; margin-top:2px;'>Meu Planner Financeiro</p>",
        unsafe_allow_html=True,
    )
    st.markdown("<hr style='border-color:#2b3e50; margin:0.7rem 0;'>", unsafe_allow_html=True)

    for label, key in PAGES.items():
        is_active = st.session_state.page == key
        if st.button(label, key=f"nav_{key}", type="primary" if is_active else "secondary"):
            st.session_state.page = key
            st.rerun()

    st.markdown("<hr style='border-color:#2b3e50; margin:0.7rem 0;'>", unsafe_allow_html=True)
    st.markdown(
        "<p style='color:#8fa8c0; font-size:0.72rem; text-align:center;'>v1.0.0 · 2026</p>",
        unsafe_allow_html=True,
    )

page = st.session_state.page

if page == "Dashboard":
    from pages.pg_dashboard import render
    render()
elif page == "Inteligencia":
    from pages.pg_inteligencia import render
    render()
elif page == "DRE":
    from pages.pg_dre import render
    render()
elif page == "FluxoCaixa":
    from pages.pg_fluxo_caixa import render
    render()
elif page == "Conciliacao":
    from pages.pg_conciliacao import render
    render()
elif page == "ImportarExtrato":
    from pages.pg_importar_extrato import render
    render()
elif page == "Lancamentos":
    from pages.pg_lancamentos import render
    render()
elif page == "Orcamento":
    from pages.pg_orcamento import render
    render()
elif page == "Cadastros":
    from pages.pg_cadastros import render
    render()
