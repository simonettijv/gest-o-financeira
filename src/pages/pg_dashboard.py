import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import (
    get_resultado_mensal, get_fluxo_mensal, get_saldos_instituicoes, get_lancamentos
)
from utils import fmt_brl, fmt_pct, card_html, MESES_PT, PALETA_GRAFICOS


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>📊 Dashboard Mensal</h2>", unsafe_allow_html=True)

    # ── Year / month filter ──────────────────────────────────────────────────
    col_y, col_m, col_spacer = st.columns([1, 1, 4])
    current_year = date.today().year
    with col_y:
        year = st.selectbox("", list(range(current_year - 3, current_year + 2)),
                            index=3, key="dash_year", label_visibility="collapsed")
    with col_m:
        month_opt = ["Todos os Meses"] + [f"{m:02d} – {MESES_PT[m]}" for m in range(1, 13)]
        sel_month = st.selectbox("", month_opt, key="dash_month", label_visibility="collapsed")
        month = None if sel_month == "Todos os Meses" else int(sel_month[:2])

    # ── Fetch data ───────────────────────────────────────────────────────────
    df_res = get_resultado_mensal(year)
    df_inst = get_saldos_instituicoes()
    df_lanc = get_lancamentos(year=year, month=month)

    # Helper: aggregate by tipo_cat
    def _sum(tipo): return df_res.loc[df_res["tipo_cat"] == tipo, "total"].sum()
    receita   = _sum("Receita")
    deducoes  = _sum("Dedução")
    custos    = _sum("Custo")
    despesas  = _sum("Despesa")
    rec_liq   = receita - deducoes
    res_bruto = rec_liq - custos
    res_liq   = res_bruto - despesas
    margem    = (res_liq / receita * 100) if receita else 0

    saldo_banco = df_inst["saldo_atual"].sum() if not df_inst.empty else 0

    # Month-specific totals (if filtered)
    if month:
        df_m = df_res[df_res["mes"] == month]
        rec_mes    = df_m.loc[df_m["tipo_cat"] == "Receita", "total"].sum()
        sai_mes    = df_m.loc[df_m["tipo_cat"].isin(["Custo","Despesa"]), "total"].sum()
        saldo_mes  = rec_mes - sai_mes
    else:
        saldo_mes = res_liq

    # ── KPI Cards ────────────────────────────────────────────────────────────
    st.markdown("<div class='section-title'>Resumo</div>", unsafe_allow_html=True)
    c1, c2, c3, c4, c5, c6 = st.columns(6)

    with c1:
        st.markdown(card_html("Receita Bruta", fmt_brl(receita), "teal"), unsafe_allow_html=True)
    with c2:
        st.markdown(card_html("Receita Líquida", fmt_brl(rec_liq), "blue"), unsafe_allow_html=True)
    with c3:
        st.markdown(card_html("Custos Totais", fmt_brl(custos + despesas), "orange"), unsafe_allow_html=True)
    with c4:
        color = "green" if res_liq >= 0 else "red"
        st.markdown(card_html("Resultado Líquido", fmt_brl(res_liq), color, f"Margem {fmt_pct(margem)}"), unsafe_allow_html=True)
    with c5:
        st.markdown(card_html("Saldo em Banco", fmt_brl(saldo_banco), "purple"), unsafe_allow_html=True)
    with c6:
        color = "green" if saldo_mes >= 0 else "red"
        label = f"Resultado {MESES_PT[month]}" if month else "Resultado no Período"
        st.markdown(card_html(label, fmt_brl(saldo_mes), color), unsafe_allow_html=True)

    st.markdown("")

    # ── Charts area ──────────────────────────────────────────────────────────
    colA, colB = st.columns([3, 2])

    # Chart 1 – Fluxo de Caixa mensal
    with colA:
        st.markdown("<div class='section-title'>Fluxo de Caixa Mensal</div>", unsafe_allow_html=True)
        df_fc = get_fluxo_mensal(year)
        if not df_fc.empty:
            ent = df_fc[df_fc["tipo"] == "Entrada"].groupby("mes")["realizado"].sum().reindex(range(1, 13), fill_value=0)
            sai = df_fc[df_fc["tipo"] == "Saída"].groupby("mes")["realizado"].sum().reindex(range(1, 13), fill_value=0)
            saldo_acum = (ent - sai).cumsum()
            meses_label = [MESES_PT[m] for m in range(1, 13)]

            fig = go.Figure()
            fig.add_bar(name="Entradas", x=meses_label, y=ent.values, marker_color="#2eb6a0")
            fig.add_bar(name="Saídas",   x=meses_label, y=sai.values, marker_color="#e67e22")
            fig.add_scatter(name="Saldo Acumulado", x=meses_label, y=saldo_acum.values,
                            mode="lines+markers", line=dict(color="#3498db", width=2.5),
                            marker=dict(size=6), yaxis="y2")
            fig.update_layout(
                barmode="group", height=300, margin=dict(t=10, b=10, l=0, r=0),
                legend=dict(orientation="h", y=1.12),
                yaxis=dict(title="R$"),
                yaxis2=dict(title="Saldo", overlaying="y", side="right", showgrid=False),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nenhum lançamento encontrado para o ano selecionado.")

    # Chart 2 – Resultado do Exercício (horizontal bar)
    with colB:
        st.markdown("<div class='section-title'>Resultado do Exercício</div>", unsafe_allow_html=True)
        labels  = ["Receita Bruta", "( - ) Deduções", "Receita Líquida",
                   "( - ) Custos", "Resultado Bruto", "( - ) Despesas", "Resultado Líquido"]
        values  = [receita, -deducoes, rec_liq, -custos, res_bruto, -despesas, res_liq]
        colors  = ["#2eb6a0", "#e74c3c", "#3498db", "#e67e22", "#27ae60", "#e74c3c",
                   "#27ae60" if res_liq >= 0 else "#e74c3c"]

        fig2 = go.Figure(go.Bar(
            x=values, y=labels,
            orientation="h",
            marker_color=colors,
            text=[fmt_brl(v) for v in values],
            textposition="outside",
        ))
        fig2.update_layout(
            height=300, margin=dict(t=10, b=10, l=0, r=80),
            xaxis=dict(showticklabels=False, showgrid=False, zeroline=True),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig2, use_container_width=True)

    # Row 2 charts
    colC, colD = st.columns(2)

    with colC:
        st.markdown("<div class='section-title'>Saldo Acumulado</div>", unsafe_allow_html=True)
        if not df_fc.empty:
            ent2 = df_fc[df_fc["tipo"] == "Entrada"].groupby("mes")["realizado"].sum().reindex(range(1, 13), fill_value=0)
            sai2 = df_fc[df_fc["tipo"] == "Saída"].groupby("mes")["realizado"].sum().reindex(range(1, 13), fill_value=0)
            acum = (ent2 - sai2).cumsum()
            meses_label = [MESES_PT[m] for m in range(1, 13)]
            fig3 = go.Figure()
            fig3.add_scatter(x=meses_label, y=acum.values, fill="tozeroy",
                             mode="lines+markers", line=dict(color="#2eb6a0", width=2.5))
            fig3.update_layout(height=260, margin=dict(t=5, b=5, l=0, r=0),
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.info("Sem dados.")

    with colD:
        st.markdown("<div class='section-title'>Distribuição de Gastos por Tipo</div>", unsafe_allow_html=True)
        ded_pct = [
            ("Custos", custos),
            ("Despesas", despesas),
            ("Deduções", deducoes),
        ]
        ded_pct = [(n, v) for n, v in ded_pct if v > 0]
        if ded_pct:
            fig4 = go.Figure(go.Pie(
                labels=[x[0] for x in ded_pct],
                values=[x[1] for x in ded_pct],
                hole=0.45,
                marker_colors=["#e67e22", "#e74c3c", "#8e44ad"],
            ))
            fig4.update_layout(height=260, margin=dict(t=10, b=10, l=0, r=0),
                               showlegend=True, legend=dict(orientation="h"),
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig4, use_container_width=True)
        else:
            st.info("Nenhum custo ou despesa registrado.")

    # ── Saldos por Instituição ───────────────────────────────────────────────
    st.markdown("<div class='section-title'>Saldos por Instituição Financeira</div>", unsafe_allow_html=True)
    if not df_inst.empty:
        df_show = df_inst[["nome", "tipo", "saldo_inicial", "entradas", "saidas", "saldo_atual"]].copy()
        df_show.columns = ["Instituição", "Tipo", "Saldo Inicial", "Entradas", "Saídas", "Saldo Atual"]
        for col in ["Saldo Inicial", "Entradas", "Saídas", "Saldo Atual"]:
            df_show[col] = df_show[col].apply(fmt_brl)
        st.dataframe(df_show, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma instituição financeira cadastrada.")

    # ── Últimos Lançamentos ──────────────────────────────────────────────────
    st.markdown("<div class='section-title'>Últimos Lançamentos</div>", unsafe_allow_html=True)
    if not df_lanc.empty:
        df_view = df_lanc.head(15)[["data", "descricao", "tipo", "valor", "categoria", "centro_custo", "status"]].copy()
        df_view.columns = ["Data", "Descrição", "Tipo", "Valor (R$)", "Categoria", "Centro de Custo", "Status"]
        df_view["Valor (R$)"] = df_view["Valor (R$)"].apply(lambda v: fmt_brl(v if v else 0))
        st.dataframe(df_view, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum lançamento encontrado. Acesse a aba **Lançamentos** para começar.")
