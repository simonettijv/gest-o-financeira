import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import (
    get_top_categorias, get_receita_por_cliente, get_despesa_por_centro_custo,
    get_resultado_mensal, get_lancamentos, fetch_all
)
from utils import fmt_brl, fmt_pct, card_html, PALETA_GRAFICOS


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>🧠 Inteligência do Negócio</h2>", unsafe_allow_html=True)

    cur_year = date.today().year
    c1, c2, _ = st.columns([1, 2, 4])
    with c1:
        year = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="intel_year")
    with c2:
        cc_df = fetch_all("centros_custo")
        cc_opts = ["Todos os Centros de Custo"] + cc_df["nome"].tolist() if not cc_df.empty else ["Todos os Centros de Custo"]
        sel_cc = st.selectbox("Centro de Custo", cc_opts, key="intel_cc")
        cc_id  = None if sel_cc == "Todos os Centros de Custo" else int(cc_df.loc[cc_df["nome"] == sel_cc, "id"].iloc[0])

    df_res = get_resultado_mensal(year)

    def _sum(tipo): return df_res.loc[df_res["tipo_cat"] == tipo, "total"].sum()
    receita  = _sum("Receita")
    custos   = _sum("Custo")
    despesas = _sum("Despesa")
    deducoes = _sum("Dedução")
    res_liq  = receita - deducoes - custos - despesas
    margem   = (res_liq / receita * 100) if receita else 0
    margem_b = ((receita - deducoes - custos) / receita * 100) if receita else 0

    # ── KPIs ─────────────────────────────────────────────────────────────────
    st.markdown("<div class='section-title'>Indicadores do Período</div>", unsafe_allow_html=True)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(card_html("Receita Bruta", fmt_brl(receita), "teal"), unsafe_allow_html=True)
    with c2:
        st.markdown(card_html("Custos Totais", fmt_brl(custos + despesas), "orange"), unsafe_allow_html=True)
    with c3:
        color = "green" if res_liq >= 0 else "red"
        st.markdown(card_html("Resultado Líquido", fmt_brl(res_liq), color), unsafe_allow_html=True)
    with c4:
        st.markdown(card_html("Margem Bruta", fmt_pct(margem_b), "blue"), unsafe_allow_html=True)
    with c5:
        st.markdown(card_html("Margem Líquida", fmt_pct(margem), "purple"), unsafe_allow_html=True)

    st.markdown("")

    # ── Row 1: Top receitas / top despesas ────────────────────────────────────
    colA, colB = st.columns(2)

    with colA:
        st.markdown("<div class='section-title'>Top Receitas por Categoria</div>", unsafe_allow_html=True)
        df_tr = get_top_categorias(year, "Receita", 10)
        if not df_tr.empty:
            fig = px.bar(
                df_tr.sort_values("total"),
                x="total", y="categoria", orientation="h",
                text=df_tr.sort_values("total")["total"].apply(fmt_brl),
                color_discrete_sequence=["#2eb6a0"],
            )
            fig.update_layout(height=320, margin=dict(t=5, b=5, l=0, r=60),
                              xaxis=dict(showticklabels=False),
                              plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Sem dados de receita.")

    with colB:
        st.markdown("<div class='section-title'>Top Despesas por Categoria</div>", unsafe_allow_html=True)
        df_td = get_top_categorias(year, "Despesa", 10)
        if not df_td.empty:
            fig2 = px.bar(
                df_td.sort_values("total"),
                x="total", y="categoria", orientation="h",
                text=df_td.sort_values("total")["total"].apply(fmt_brl),
                color_discrete_sequence=["#e74c3c"],
            )
            fig2.update_layout(height=320, margin=dict(t=5, b=5, l=0, r=60),
                               xaxis=dict(showticklabels=False),
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("Sem dados de despesa.")

    # ── Row 2: By cost center / by client ────────────────────────────────────
    colC, colD = st.columns(2)

    with colC:
        st.markdown("<div class='section-title'>Gastos por Centro de Custo</div>", unsafe_allow_html=True)
        df_cc2 = get_despesa_por_centro_custo(year)
        if not df_cc2.empty:
            fig3 = go.Figure(go.Pie(
                labels=df_cc2["centro_custo"].tolist(),
                values=df_cc2["total"].tolist(),
                hole=0.42,
                marker=dict(colors=PALETA_GRAFICOS),
                textinfo="label+percent",
            ))
            fig3.update_layout(height=320, margin=dict(t=10, b=10, l=0, r=0),
                               showlegend=False,
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.info("Nenhum gasto com centro de custo registrado.")

    with colD:
        st.markdown("<div class='section-title'>Top Receitas por Cliente</div>", unsafe_allow_html=True)
        df_cli = get_receita_por_cliente(year, 10)
        if not df_cli.empty:
            fig4 = px.bar(
                df_cli.sort_values("total"),
                x="total", y="cliente", orientation="h",
                text=df_cli.sort_values("total")["total"].apply(fmt_brl),
                color_discrete_sequence=["#3498db"],
            )
            fig4.update_layout(height=320, margin=dict(t=5, b=5, l=0, r=60),
                               xaxis=dict(showticklabels=False),
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig4, use_container_width=True)
        else:
            st.info("Sem receitas vinculadas a clientes.")

    # ── Custos por categoria (Treemap) ────────────────────────────────────────
    st.markdown("<div class='section-title'>Análise de Custos (Mapa de Árvore)</div>", unsafe_allow_html=True)
    df_tc = get_top_categorias(year, "Custo", 20)
    if not df_tc.empty:
        fig5 = px.treemap(
            df_tc, path=["categoria"], values="total",
            color="total", color_continuous_scale="teal",
        )
        fig5.update_layout(height=320, margin=dict(t=5, b=5, l=0, r=0))
        st.plotly_chart(fig5, use_container_width=True)
    else:
        st.info("Sem custos registrados para o período.")

    # ── Receita mensal por categoria ──────────────────────────────────────────
    st.markdown("<div class='section-title'>Evolução Mensal – Receita vs Custos+Despesas</div>", unsafe_allow_html=True)
    df_evo = get_resultado_mensal(year)
    if not df_evo.empty:
        pivot = df_evo.pivot_table(index="mes", columns="tipo_cat", values="total", aggfunc="sum").fillna(0).reset_index()
        for col in ["Receita", "Custo", "Despesa", "Dedução"]:
            if col not in pivot.columns:
                pivot[col] = 0.0
        pivot["Total Gastos"] = pivot["Custo"] + pivot["Despesa"]
        pivot["Resultado"]    = pivot["Receita"] - pivot["Dedução"] - pivot["Total Gastos"]

        from utils import MESES_PT
        labels = [MESES_PT[int(m)] for m in pivot["mes"].tolist()]
        fig6 = go.Figure()
        fig6.add_scatter(name="Receita",        x=labels, y=pivot["Receita"].tolist(),
                         mode="lines+markers", line=dict(color="#2eb6a0", width=3))
        fig6.add_scatter(name="Total Gastos",   x=labels, y=pivot["Total Gastos"].tolist(),
                         mode="lines+markers", line=dict(color="#e74c3c", width=3))
        fig6.add_scatter(name="Resultado",      x=labels, y=pivot["Resultado"].tolist(),
                         mode="lines+markers", line=dict(color="#3498db", width=2, dash="dot"))
        fig6.update_layout(
            height=300, margin=dict(t=10, b=10, l=0, r=0),
            legend=dict(orientation="h", y=1.12),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig6, use_container_width=True)
