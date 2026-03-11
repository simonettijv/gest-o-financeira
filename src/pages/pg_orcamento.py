import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import (
    fetch_all, fetch_df, insert_record, update_record, hard_delete,
    get_orcamento_vs_realizado
)
from utils import fmt_brl, fmt_pct, MESES_PT


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>🎯 Orçamento</h2>", unsafe_allow_html=True)

    cur_year = date.today().year
    tabs = st.tabs(["📊 Acompanhamento", "➕ Cadastrar Orçamento", "📋 Histórico"])

    df_cat = fetch_all("categorias")
    df_cc  = fetch_all("centros_custo")
    cat_map = dict(zip(df_cat["id"].tolist(), df_cat["nome"].tolist())) if not df_cat.empty else {}
    cc_map  = dict(zip(df_cc["id"].tolist(),  df_cc["nome"].tolist()))  if not df_cc.empty else {}

    # ── Tab 1 – Tracking ─────────────────────────────────────────────────────
    with tabs[0]:
        c1, _ = st.columns([1, 4])
        with c1:
            year = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="orc_year_a")

        df_ov = get_orcamento_vs_realizado(year)

        if df_ov.empty:
            st.info("Nenhum orçamento cadastrado para o ano. Acesse a aba **Cadastrar Orçamento**.")
        else:
            # Aggregate totals
            total_orc   = df_ov["orcado"].sum()
            total_real  = df_ov["realizado"].sum()
            pct_exec    = (total_real / total_orc * 100) if total_orc else 0
            diferenca   = total_orc - total_real

            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.metric("Orçado Total", fmt_brl(total_orc))
            with c2:
                st.metric("Realizado Total", fmt_brl(total_real))
            with c3:
                st.metric("Execução Orçamentária", fmt_pct(pct_exec))
            with c4:
                st.metric("Saldo do Orçamento", fmt_brl(diferenca))

            # Chart: Orçado vs Realizado by category
            st.markdown("<div class='section-title'>Orçado vs Realizado por Categoria</div>", unsafe_allow_html=True)
            cat_agg = df_ov.groupby("categoria")[["orcado", "realizado"]].sum().reset_index()
            cat_agg = cat_agg.sort_values("orcado", ascending=False).head(20)

            fig = go.Figure()
            fig.add_bar(name="Orçado",    x=cat_agg["categoria"].tolist(), y=cat_agg["orcado"].tolist(),    marker_color="#3498db")
            fig.add_bar(name="Realizado", x=cat_agg["categoria"].tolist(), y=cat_agg["realizado"].tolist(), marker_color="#2eb6a0")
            fig.update_layout(
                barmode="group", height=360, margin=dict(t=10, b=10, l=0, r=0),
                legend=dict(orientation="h", y=1.12),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)

            # Monthly chart
            st.markdown("<div class='section-title'>Orçado vs Realizado por Mês</div>", unsafe_allow_html=True)
            mes_agg = df_ov.groupby("mes")[["orcado", "realizado"]].sum().reset_index()
            mes_agg = mes_agg.sort_values("mes")
            mes_labels = [MESES_PT[int(m)] for m in mes_agg["mes"].tolist()]

            fig2 = go.Figure()
            fig2.add_bar(name="Orçado",    x=mes_labels, y=mes_agg["orcado"].tolist(),    marker_color="#3498db")
            fig2.add_bar(name="Realizado", x=mes_labels, y=mes_agg["realizado"].tolist(), marker_color="#2eb6a0")
            fig2.update_layout(
                barmode="group", height=300, margin=dict(t=10, b=10, l=0, r=0),
                legend=dict(orientation="h", y=1.12),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig2, use_container_width=True)

            # Detail table
            st.markdown("<div class='section-title'>Tabela Detalhada</div>", unsafe_allow_html=True)
            df_show = df_ov.copy()
            df_show["% Exec."] = df_show.apply(
                lambda r: fmt_pct(r["realizado"] / r["orcado"] * 100) if r["orcado"] else "–", axis=1
            )
            df_show["Orçado (R$)"]    = df_show["orcado"].apply(fmt_brl)
            df_show["Realizado (R$)"] = df_show["realizado"].apply(fmt_brl)
            df_show["Mês"] = df_show["mes"].apply(lambda m: MESES_PT[int(m)] if m else "–")
            st.dataframe(
                df_show[["Mês", "categoria", "Orçado (R$)", "Realizado (R$)", "% Exec."]].rename(
                    columns={"categoria": "Categoria"}
                ),
                use_container_width=True, hide_index=True,
            )

    # ── Tab 2 – Add budget ───────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("<div class='section-title'>Novo Orçamento</div>", unsafe_allow_html=True)
        with st.form("form_orc"):
            c1, c2, c3 = st.columns(3)
            with c1:
                orc_ano = st.selectbox("Ano *", list(range(cur_year - 1, cur_year + 4)), index=1, key="orc_ano")
            with c2:
                mes_opts = [f"{m:02d} – {MESES_PT[m]}" for m in range(1, 13)]
                orc_mes_sel = st.selectbox("Mês *", mes_opts, key="orc_mes")
                orc_mes = int(orc_mes_sel[:2])
            with c3:
                orc_val = st.number_input("Valor Orçado (R$) *", min_value=0.01, step=0.01, format="%.2f", key="orc_val")

            cat_opts = [""] + list(cat_map.values())
            cc_opts  = [""] + list(cc_map.values())
            c4, c5 = st.columns(2)
            with c4:
                orc_cat = st.selectbox("Categoria", cat_opts, key="orc_cat")
            with c5:
                orc_cc = st.selectbox("Centro de Custo", cc_opts, key="orc_cc_sel")

            submitted = st.form_submit_button("💾 Salvar Orçamento", type="primary")
            if submitted:
                rev_cat = {v: k for k, v in cat_map.items()}
                rev_cc  = {v: k for k, v in cc_map.items()}
                payload = {
                    "ano":           int(orc_ano),
                    "mes":           orc_mes,
                    "valor":         float(orc_val),
                    "categoria_id":  rev_cat.get(orc_cat),
                    "centro_custo_id": rev_cc.get(orc_cc),
                }
                insert_record("orcamento", payload)
                st.success("Orçamento salvo!")
                st.rerun()

    # ── Tab 3 – History ──────────────────────────────────────────────────────
    with tabs[2]:
        c1, _ = st.columns([1, 4])
        with c1:
            year_h = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="orc_year_h")

        df_hist = fetch_df(
            """
            SELECT o.id, o.ano, o.mes, o.valor,
                   c.nome AS categoria, cc.nome AS centro_custo
            FROM orcamento o
            LEFT JOIN categorias   c  ON o.categoria_id    = c.id
            LEFT JOIN centros_custo cc ON o.centro_custo_id = cc.id
            WHERE o.ano = ?
            ORDER BY o.mes, c.nome
            """,
            [str(year_h)],
        )

        if df_hist.empty:
            st.info("Nenhum orçamento cadastrado para o ano.")
        else:
            df_hist["mes_nome"] = df_hist["mes"].apply(lambda m: MESES_PT[int(m)])
            df_hist["valor_fmt"] = df_hist["valor"].apply(fmt_brl)
            st.dataframe(
                df_hist[["id", "mes_nome", "categoria", "centro_custo", "valor_fmt"]].rename(
                    columns={"id": "ID", "mes_nome": "Mês", "categoria": "Categoria",
                             "centro_custo": "Centro de Custo", "valor_fmt": "Valor"}
                ),
                use_container_width=True, hide_index=True,
            )

            del_id = st.number_input("ID a excluir", min_value=1, step=1, key="orc_del_id")
            if st.button("🗑️ Excluir Orçamento", key="orc_del_btn"):
                hard_delete("orcamento", int(del_id))
                st.success("Excluído.")
                st.rerun()
