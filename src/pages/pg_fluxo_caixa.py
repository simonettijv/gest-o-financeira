import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import get_fluxo_mensal, get_fluxo_diario, get_saldos_instituicoes, fetch_all
from utils import fmt_brl, MESES_PT


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>💧 Fluxo de Caixa</h2>", unsafe_allow_html=True)

    cur_year = date.today().year
    cur_month = date.today().month

    tabs = st.tabs(["📅 Visão Anual", "📆 Visão Diária"])

    # ── Tab 1 – Annual ───────────────────────────────────────────────────────
    with tabs[0]:
        c1, _ = st.columns([1, 4])
        with c1:
            year = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="fc_year_a")

        df = get_fluxo_mensal(year)

        if df.empty:
            st.info("Nenhum dado encontrado para o ano selecionado.")
        else:
            # Pivot entradas/saidas realized
            ent = df[df["tipo"] == "Entrada"].groupby("mes")["realizado"].sum().reindex(range(1, 13), fill_value=0)
            sai = df[df["tipo"] == "Saída"].groupby("mes")["realizado"].sum().reindex(range(1, 13), fill_value=0)
            ent_prev = df[df["tipo"] == "Entrada"].groupby("mes")["previsto"].sum().reindex(range(1, 13), fill_value=0)
            sai_prev = df[df["tipo"] == "Saída"].groupby("mes")["previsto"].sum().reindex(range(1, 13), fill_value=0)

            saldo_m    = ent - sai
            saldo_acum = saldo_m.cumsum()
            labels     = [MESES_PT[m] for m in range(1, 13)]

            # Summary cards
            c1, c2, c3, c4 = st.columns(4)
            with c1: st.metric("Total Entradas", fmt_brl(ent.sum()))
            with c2: st.metric("Total Saídas", fmt_brl(sai.sum()))
            with c3: st.metric("Resultado", fmt_brl(saldo_m.sum()))
            with c4: st.metric("Saldo Acumulado Final", fmt_brl(saldo_acum.iloc[-1]))

            st.markdown("<div class='section-title'>Entradas vs Saídas Mensais</div>", unsafe_allow_html=True)
            fig = go.Figure()
            fig.add_bar(name="Entradas Realizadas", x=labels, y=ent.values,    marker_color="#2eb6a0")
            fig.add_bar(name="Saídas Realizadas",   x=labels, y=sai.values,    marker_color="#e74c3c")
            fig.add_bar(name="Entradas Previstas",  x=labels, y=ent_prev.values, marker_color="#a8e6d9", opacity=0.6)
            fig.add_bar(name="Saídas Previstas",    x=labels, y=sai_prev.values, marker_color="#f5b7b1", opacity=0.6)
            fig.update_layout(
                barmode="group", height=340, margin=dict(t=10, b=10, l=0, r=0),
                legend=dict(orientation="h", y=1.12),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)

            st.markdown("<div class='section-title'>Saldo Mensal e Saldo Acumulado</div>", unsafe_allow_html=True)
            fig2 = go.Figure()
            bar_colors = ["#27ae60" if v >= 0 else "#e74c3c" for v in saldo_m.values]
            fig2.add_bar(name="Saldo Mensal", x=labels, y=saldo_m.values, marker_color=bar_colors)
            fig2.add_scatter(name="Saldo Acumulado", x=labels, y=saldo_acum.values,
                             mode="lines+markers", line=dict(color="#3498db", width=3),
                             marker=dict(size=8), yaxis="y2")
            fig2.update_layout(
                barmode="group", height=300, margin=dict(t=10, b=10, l=0, r=0),
                yaxis=dict(title="R$ Mensal"),
                yaxis2=dict(title="Acumulado", overlaying="y", side="right", showgrid=False),
                legend=dict(orientation="h", y=1.12),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig2, use_container_width=True)

            # Annual table
            st.markdown("<div class='section-title'>Tabela Anual</div>", unsafe_allow_html=True)
            df_table = pd.DataFrame({
                "Mês": labels,
                "Entradas (R$)": [fmt_brl(v) for v in ent.values],
                "Saídas (R$)":   [fmt_brl(v) for v in sai.values],
                "Saldo Mensal":  [fmt_brl(v) for v in saldo_m.values],
                "Saldo Acumulado": [fmt_brl(v) for v in saldo_acum.values],
            })
            st.dataframe(df_table, use_container_width=True, hide_index=True)

    # ── Tab 2 – Daily ────────────────────────────────────────────────────────
    with tabs[1]:
        c1, c2, _ = st.columns([1, 1, 3])
        with c1:
            year_d = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="fc_year_d")
        with c2:
            month_opts = [f"{m:02d} – {MESES_PT[m]}" for m in range(1, 13)]
            sel_m = st.selectbox("Mês", month_opts,
                                 index=cur_month - 1, key="fc_month_d")
            month_d = int(sel_m[:2])

        df_d = get_fluxo_diario(year_d, month_d)
        inst_df = get_saldos_instituicoes()

        if df_d.empty:
            st.info("Nenhum lançamento para o período selecionado.")
        else:
            # Build daily pivot
            ent_d = df_d[df_d["tipo"] == "Entrada"].groupby("data")["total"].sum()
            sai_d = df_d[df_d["tipo"] == "Saída"].groupby("data")["total"].sum()
            all_dates = sorted(set(ent_d.index.tolist() + sai_d.index.tolist()))
            ent_d = ent_d.reindex(all_dates, fill_value=0)
            sai_d = sai_d.reindex(all_dates, fill_value=0)
            saldo_d     = ent_d - sai_d
            saldo_acum_d = saldo_d.cumsum()

            c1, c2, c3 = st.columns(3)
            with c1: st.metric("Entradas no Mês", fmt_brl(ent_d.sum()))
            with c2: st.metric("Saídas no Mês", fmt_brl(sai_d.sum()))
            with c3: st.metric("Saldo do Mês", fmt_brl(saldo_d.sum()))

            st.markdown("<div class='section-title'>Fluxo Diário</div>", unsafe_allow_html=True)
            dates_label = [str(d)[8:10] for d in all_dates]
            fig3 = go.Figure()
            fig3.add_bar(name="Entradas", x=dates_label, y=ent_d.values, marker_color="#2eb6a0")
            fig3.add_bar(name="Saídas",   x=dates_label, y=sai_d.values, marker_color="#e74c3c")
            fig3.add_scatter(name="Saldo Acumulado", x=dates_label, y=saldo_acum_d.values,
                             mode="lines+markers", line=dict(color="#3498db", width=2.5),
                             marker=dict(size=5), yaxis="y2")
            fig3.update_layout(
                barmode="group", height=320, margin=dict(t=10, b=10, l=0, r=0),
                xaxis_title="Dia",
                yaxis2=dict(overlaying="y", side="right", showgrid=False),
                legend=dict(orientation="h", y=1.12),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig3, use_container_width=True)

            # Daily table
            st.markdown("<div class='section-title'>Tabela Diária</div>", unsafe_allow_html=True)
            df_dt = pd.DataFrame({
                "Data": all_dates,
                "Entradas (R$)": [fmt_brl(v) for v in ent_d.values],
                "Saídas (R$)":   [fmt_brl(v) for v in sai_d.values],
                "Saldo Dia":     [fmt_brl(v) for v in saldo_d.values],
                "Saldo Acumulado": [fmt_brl(v) for v in saldo_acum_d.values],
            })
            st.dataframe(df_dt, use_container_width=True, hide_index=True)
