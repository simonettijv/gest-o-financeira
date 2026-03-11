import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import get_conciliacao, get_saldos_instituicoes, fetch_all
from utils import fmt_brl, MESES_PT


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>🏦 Conciliação Bancária</h2>", unsafe_allow_html=True)

    df_inst = get_saldos_instituicoes()

    if df_inst.empty:
        st.warning("Nenhuma instituição financeira cadastrada. Acesse Cadastros para adicionar.")
        return

    cur_year  = date.today().year
    cur_month = date.today().month

    c1, c2, c3, _ = st.columns([1, 1, 2, 2])
    with c1:
        year = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="conc_year")
    with c2:
        month_opts = [f"{m:02d} – {MESES_PT[m]}" for m in range(1, 13)]
        sel_m = st.selectbox("Mês", month_opts, index=cur_month - 1, key="conc_month")
        month = int(sel_m[:2])
    with c3:
        inst_opts = df_inst["nome"].tolist()
        sel_inst = st.selectbox("Instituição Financeira", inst_opts, key="conc_inst")
        inst_id  = int(df_inst.loc[df_inst["nome"] == sel_inst, "id"].iloc[0])

    # ── Saldo summary cards ──────────────────────────────────────────────────
    inst_row    = df_inst.loc[df_inst["id"] == inst_id].iloc[0]
    saldo_ini   = float(inst_row["saldo_inicial"])
    saldo_atual = float(inst_row["saldo_atual"])

    c1, c2, c3 = st.columns(3)
    with c1: st.metric("Saldo Inicial", fmt_brl(saldo_ini))
    with c2:
        ent_mes = 0.0
        sai_mes = 0.0  # will be updated after fetch
    with c3: st.metric("Saldo Atual (Geral)", fmt_brl(saldo_atual))

    # ── Fetch transactions ───────────────────────────────────────────────────
    df = get_conciliacao(year, month, inst_id)

    if df.empty:
        st.info(f"Nenhum lançamento encontrado em {MESES_PT[month]}/{year} para {sel_inst}.")
        return

    # Compute running balance starting from saldo_inicial
    df = df.copy()
    df["sinal"] = df["tipo"].apply(lambda t: 1 if t == "Entrada" else -1)
    df["mov"]   = df["valor"] * df["sinal"]
    # Only "Pago" affects balance
    df["mov_real"] = df.apply(lambda r: r["mov"] if r["status"] == "Pago" else 0, axis=1)
    df["saldo_acum"] = saldo_ini + df["mov_real"].cumsum()

    ent_mes = df.loc[(df["tipo"] == "Entrada") & (df["status"] == "Pago"), "valor"].sum()
    sai_mes = df.loc[(df["tipo"] == "Saída")   & (df["status"] == "Pago"), "valor"].sum()
    saldo_mes = ent_mes - sai_mes

    with c2:
        st.metric(f"Movimentação {MESES_PT[month]}", fmt_brl(saldo_mes))

    cA, cB = st.columns(2)
    with cA:
        st.metric("Entradas no Mês", fmt_brl(ent_mes))
    with cB:
        st.metric("Saídas no Mês", fmt_brl(sai_mes))

    # ── Chart – Saldo acumulado ──────────────────────────────────────────────
    st.markdown("<div class='section-title'>Saldo ao Longo do Mês</div>", unsafe_allow_html=True)
    day_labels = [row["data"][8:10] for _, row in df.iterrows()]
    fig = go.Figure()
    fig.add_scatter(
        x=day_labels, y=df["saldo_acum"].tolist(),
        mode="lines+markers",
        line=dict(color="#2eb6a0", width=2.5),
        fill="tozeroy",
        fillcolor="rgba(46,182,160,0.12)",
        marker=dict(size=5),
    )
    fig.update_layout(
        height=260, margin=dict(t=10, b=10, l=0, r=0),
        xaxis_title="Dia",
        yaxis_title="Saldo (R$)",
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Transaction table ────────────────────────────────────────────────────
    st.markdown("<div class='section-title'>Extrato do Mês</div>", unsafe_allow_html=True)
    df_show = df[["data", "descricao", "tipo", "valor", "status", "saldo_acum"]].copy()
    df_show["valor"]      = df_show["valor"].apply(fmt_brl)
    df_show["saldo_acum"] = df_show["saldo_acum"].apply(fmt_brl)
    df_show.columns = ["Data", "Descrição", "Tipo", "Valor", "Status", "Saldo Acumulado"]
    st.dataframe(df_show, use_container_width=True, hide_index=True)

    # ── All institutions summary ─────────────────────────────────────────────
    st.markdown("<div class='section-title'>Saldo de Todas as Instituições</div>", unsafe_allow_html=True)
    df_all = df_inst[["nome", "tipo", "saldo_inicial", "entradas", "saidas", "saldo_atual"]].copy()
    df_all.columns = ["Instituição", "Tipo", "Saldo Inicial", "Entradas", "Saídas", "Saldo Atual"]
    for col in ["Saldo Inicial", "Entradas", "Saídas", "Saldo Atual"]:
        df_all[col] = df_all[col].apply(fmt_brl)
    st.dataframe(df_all, use_container_width=True, hide_index=True)
