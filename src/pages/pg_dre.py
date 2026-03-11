import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import get_dre_data, fetch_all
from utils import fmt_brl, fmt_pct, MESES_PT


_TIPO_ORDER = {"Receita": 0, "Dedução": 1, "Custo": 2, "Despesa": 3}


def _build_dre(df: pd.DataFrame, meses_sel: list[int]) -> pd.DataFrame:
    """Pivot and aggregate DRE data into display rows."""
    if df.empty:
        return pd.DataFrame()

    df = df[df["mes"].isin(meses_sel)].copy()

    pivot = (
        df.groupby(["categoria", "tipo_cat"])["total"]
        .sum()
        .reset_index()
    )

    rows = []

    def _section(tipo_label: str, display_label: str, signal: int = 1):
        sub = pivot[pivot["tipo_cat"] == tipo_label].copy()
        section_total = sub["total"].sum() * signal
        rows.append(
            {
                "Conta": display_label,
                "Total": section_total,
                "_level": 0,
                "_tipo": tipo_label,
                "_subtotal": True,
            }
        )
        for _, r in sub.iterrows():
            rows.append(
                {
                    "Conta": f"    {r['categoria']}",
                    "Total": r["total"] * signal,
                    "_level": 1,
                    "_tipo": tipo_label,
                    "_subtotal": False,
                }
            )
        return section_total

    receita   = _section("Receita",  "▶ Receita Bruta",          1)
    deducoes  = _section("Dedução",  "( - ) Deduções da Receita", -1)
    rec_liq   = receita - abs(deducoes)
    rows.append({"Conta": "= Receita Líquida", "Total": rec_liq, "_level": 0, "_tipo": "resul", "_subtotal": True})
    custos    = _section("Custo",    "( - ) Custos",              -1)
    res_bruto = rec_liq - abs(custos)
    rows.append({"Conta": "= Resultado Bruto", "Total": res_bruto, "_level": 0, "_tipo": "resul", "_subtotal": True})
    despesas  = _section("Despesa",  "( - ) Despesas Operacionais", -1)
    res_liq   = res_bruto - abs(despesas)
    rows.append({"Conta": "= Resultado Líquido (Lucro / Prejuízo)", "Total": res_liq, "_level": 0, "_tipo": "resul_final", "_subtotal": True})

    return pd.DataFrame(rows)


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>📋 DRE – Demonstração do Resultado do Exercício</h2>", unsafe_allow_html=True)

    cur_year = date.today().year
    c1, c2, _ = st.columns([1, 2, 3])
    with c1:
        year = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="dre_year")
    with c2:
        all_months = [f"{m:02d} – {MESES_PT[m]}" for m in range(1, 13)]
        sel_months = st.multiselect("Meses (deixe em branco = todos)", all_months, key="dre_months")
        meses_sel = [int(m[:2]) for m in sel_months] if sel_months else list(range(1, 13))

    df_raw = get_dre_data(year)
    df_dre = _build_dre(df_raw, meses_sel)

    if df_dre.empty:
        st.info("Nenhum lançamento encontrado para o período selecionado.")
        return

    # Build monthly columns view
    st.markdown("<div class='section-title'>DRE Consolidado</div>", unsafe_allow_html=True)

    # Consolidated DRE table
    def _row_style(row):
        if row["_tipo"] == "resul_final":
            color = "#27ae60" if row["Total"] >= 0 else "#e74c3c"
            return f"background-color:{color}; color:white; font-weight:700"
        if row["_subtotal"] and row["_level"] == 0:
            return "background-color:#eaf4f2; font-weight:600"
        return ""

    # Display table
    display_df = df_dre[["Conta", "Total"]].copy()
    display_df["Total (R$)"] = display_df["Total"].apply(fmt_brl)

    # Simple colored display using dataframe
    st.dataframe(
        display_df[["Conta", "Total (R$)"]],
        use_container_width=True,
        hide_index=True,
        height=600,
    )

    # ── DRE Waterfall Chart ──────────────────────────────────────────────────
    st.markdown("<div class='section-title'>Demonstração Visual (Cascata)</div>", unsafe_allow_html=True)

    # Summary items for waterfall
    df_raw_all = df_raw[df_raw["mes"].isin(meses_sel)]
    receita   = df_raw_all.loc[df_raw_all["tipo_cat"] == "Receita",  "total"].sum()
    deducoes  = df_raw_all.loc[df_raw_all["tipo_cat"] == "Dedução",  "total"].sum()
    custos    = df_raw_all.loc[df_raw_all["tipo_cat"] == "Custo",    "total"].sum()
    despesas  = df_raw_all.loc[df_raw_all["tipo_cat"] == "Despesa",  "total"].sum()
    rec_liq   = receita - deducoes
    res_bruto = rec_liq - custos
    res_liq   = res_bruto - despesas

    labels = ["Receita Bruta", "Deduções", "Receita Líquida", "Custos", "Resultado Bruto",
              "Despesas", "Resultado Líquido"]
    values = [receita, -deducoes, rec_liq, -custos, res_bruto, -despesas, res_liq]
    colors = ["#2eb6a0", "#e74c3c", "#3498db", "#e67e22", "#27ae60", "#e74c3c",
              "#27ae60" if res_liq >= 0 else "#e74c3c"]

    fig = go.Figure(go.Bar(
        x=labels, y=values, marker_color=colors,
        text=[fmt_brl(v) for v in values], textposition="outside",
    ))
    fig.update_layout(
        height=360, margin=dict(t=20, b=10, l=0, r=0),
        xaxis_title="",
        yaxis=dict(showticklabels=False, showgrid=False),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Monthly evolution ────────────────────────────────────────────────────
    st.markdown("<div class='section-title'>Evolução Mensal do Resultado</div>", unsafe_allow_html=True)

    if not df_raw.empty:
        monthly = (
            df_raw.groupby(["mes", "tipo_cat"])["total"]
            .sum()
            .reset_index()
        )
        pivot_m = monthly.pivot_table(index="mes", columns="tipo_cat", values="total", aggfunc="sum").fillna(0).reset_index()
        for col in ["Receita", "Dedução", "Custo", "Despesa"]:
            if col not in pivot_m.columns:
                pivot_m[col] = 0.0
        pivot_m["Resultado"] = pivot_m["Receita"] - pivot_m["Dedução"] - pivot_m["Custo"] - pivot_m["Despesa"]

        meses_label = [MESES_PT[m] for m in pivot_m["mes"].tolist()]
        fig2 = go.Figure()
        fig2.add_bar(name="Receita",    x=meses_label, y=pivot_m["Receita"].tolist(),    marker_color="#2eb6a0")
        fig2.add_bar(name="Custos",     x=meses_label, y=pivot_m["Custo"].tolist(),      marker_color="#e67e22")
        fig2.add_bar(name="Despesas",   x=meses_label, y=pivot_m["Despesa"].tolist(),    marker_color="#e74c3c")
        fig2.add_scatter(name="Resultado", x=meses_label, y=pivot_m["Resultado"].tolist(),
                         mode="lines+markers", line=dict(color="#3498db", width=2.5), marker=dict(size=7))
        fig2.update_layout(
            barmode="group", height=340, margin=dict(t=10, b=10, l=0, r=0),
            legend=dict(orientation="h", y=1.12),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig2, use_container_width=True)
