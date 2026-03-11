import streamlit as st
import pandas as pd
from datetime import date, timedelta

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import (
    fetch_all, get_lancamentos, insert_record, update_record, hard_delete
)
from utils import fmt_brl, MESES_PT


def _opt_map(df: pd.DataFrame, id_col="id", name_col="nome") -> dict:
    """Return {id: name} dict from a dataframe."""
    if df.empty:
        return {}
    return dict(zip(df[id_col].tolist(), df[name_col].tolist()))


def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>📝 Lançamentos</h2>", unsafe_allow_html=True)

    tabs = st.tabs(["📋 Consulta & Edição", "➕ Novo Lançamento"])

    # ── Reference data ───────────────────────────────────────────────────────
    df_cat   = fetch_all("categorias")
    df_cc    = fetch_all("centros_custo")
    df_fp    = fetch_all("formas_pagamento")
    df_inst  = fetch_all("instituicoes_financeiras")
    df_cli   = fetch_all("clientes")
    df_forn  = fetch_all("fornecedores")
    df_cart  = fetch_all("cartoes_credito")

    cat_map  = _opt_map(df_cat)
    cc_map   = _opt_map(df_cc)
    fp_map   = _opt_map(df_fp)
    inst_map = _opt_map(df_inst)
    cli_map  = _opt_map(df_cli)
    forn_map = _opt_map(df_forn)
    cart_map = _opt_map(df_cart)

    # Helper to reverse map (name → id)
    def rev(m): return {v: k for k, v in m.items()}

    # ── Tab 1 – List ─────────────────────────────────────────────────────────
    with tabs[0]:
        st.markdown("<div class='section-title'>Filtros</div>", unsafe_allow_html=True)
        fc1, fc2, fc3, fc4, fc5 = st.columns([1, 1, 2, 2, 2])
        cur_year = date.today().year
        with fc1:
            year = st.selectbox("Ano", list(range(cur_year - 3, cur_year + 2)), index=3, key="lc_year")
        with fc2:
            m_opts = ["Todos"] + [f"{m:02d} – {MESES_PT[m]}" for m in range(1, 13)]
            sel_m = st.selectbox("Mês", m_opts, key="lc_month")
            month = None if sel_m == "Todos" else int(sel_m[:2])
        with fc3:
            tipo_f = st.selectbox("Tipo", ["Todos", "Entrada", "Saída"], key="lc_tipo")
        with fc4:
            status_f = st.selectbox("Status", ["Todos", "Pago", "Pendente", "Cancelado"], key="lc_status")
        with fc5:
            cc_opts = ["Todos"] + list(cc_map.values())
            sel_cc = st.selectbox("Centro de Custo", cc_opts, key="lc_cc")
            cc_id_f = None if sel_cc == "Todos" else rev(cc_map).get(sel_cc)

        df = get_lancamentos(
            year=year,
            month=month,
            tipo=None if tipo_f == "Todos" else tipo_f,
            status=None if status_f == "Todos" else status_f,
            centro_custo_id=cc_id_f,
        )

        # Summary cards
        c1, c2, c3 = st.columns(3)
        ent_total = df.loc[df["tipo"] == "Entrada", "valor"].sum()
        sai_total = df.loc[df["tipo"] == "Saída", "valor"].sum()
        saldo     = ent_total - sai_total
        with c1:
            st.metric("Entradas", fmt_brl(ent_total))
        with c2:
            st.metric("Saídas", fmt_brl(sai_total))
        with c3:
            st.metric("Saldo", fmt_brl(saldo))

        st.markdown("<div class='section-title'>Lançamentos</div>", unsafe_allow_html=True)

        if df.empty:
            st.info("Nenhum lançamento encontrado com os filtros selecionados.")
        else:
            df_view = df[
                ["id", "data", "descricao", "tipo", "valor", "categoria", "centro_custo", "forma_pagamento", "status"]
            ].copy()
            df_view["valor_fmt"] = df_view["valor"].apply(fmt_brl)
            display_cols = {
                "id": "ID", "data": "Data", "descricao": "Descrição", "tipo": "Tipo",
                "valor_fmt": "Valor", "categoria": "Categoria",
                "centro_custo": "Centro de Custo", "forma_pagamento": "Pagamento", "status": "Status",
            }
            st.dataframe(df_view[list(display_cols.keys())].rename(columns=display_cols),
                         use_container_width=True, hide_index=True)

            st.markdown("<div class='section-title'>Editar / Excluir Lançamento</div>", unsafe_allow_html=True)
            edit_id = st.number_input("ID do Lançamento para editar ou excluir", min_value=1, step=1, key="lc_edit_id")
            row = df[df["id"] == edit_id]

            if not row.empty:
                row = row.iloc[0]
                with st.expander("Editar lançamento selecionado", expanded=True):
                    _render_form(
                        key_prefix="edit",
                        cat_map=cat_map, cc_map=cc_map, fp_map=fp_map,
                        inst_map=inst_map, cli_map=cli_map, forn_map=forn_map, cart_map=cart_map,
                        defaults=row,
                    )
                    col_save, col_del, _ = st.columns([1, 1, 4])
                    with col_save:
                        if st.button("💾 Salvar Alterações", key="lc_save_edit"):
                            payload = _collect_form("edit", cat_map, cc_map, fp_map, inst_map, cli_map, forn_map, cart_map)
                            if payload:
                                update_record("lancamentos", int(edit_id), payload)
                                st.success("Lançamento atualizado!")
                                st.rerun()
                    with col_del:
                        if st.button("🗑️ Excluir", key="lc_del"):
                            hard_delete("lancamentos", int(edit_id))
                            st.success("Lançamento excluído.")
                            st.rerun()

    # ── Tab 2 – New ──────────────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("<div class='section-title'>Registrar Novo Lançamento</div>", unsafe_allow_html=True)
        _render_form(
            key_prefix="new",
            cat_map=cat_map, cc_map=cc_map, fp_map=fp_map,
            inst_map=inst_map, cli_map=cli_map, forn_map=forn_map, cart_map=cart_map,
        )

        # Repeat / installments
        with st.expander("⚙️ Opções avançadas (parcelamento)"):
            col_pa, col_pt = st.columns(2)
            with col_pa:
                p_atual = st.number_input("Parcela atual", min_value=1, value=1, key="new_parcela_atual")
            with col_pt:
                p_total = st.number_input("Total de parcelas", min_value=1, value=1, key="new_parcela_total")

        if st.button("✅ Salvar Lançamento", type="primary", key="lc_save_new"):
            payload = _collect_form("new", cat_map, cc_map, fp_map, inst_map, cli_map, forn_map, cart_map)
            if payload:
                payload["parcela_atual"]  = int(st.session_state.get("new_parcela_atual", 1))
                payload["total_parcelas"] = int(st.session_state.get("new_parcela_total", 1))
                insert_record("lancamentos", payload)
                st.success("Lançamento salvo com sucesso!")
                st.rerun()


# ─── Shared form helpers ─────────────────────────────────────────────────────

def _render_form(key_prefix, cat_map, cc_map, fp_map, inst_map, cli_map, forn_map, cart_map, defaults=None):
    d = defaults

    def _val(col, fallback=None):
        if d is None:
            return fallback
        v = d[col] if col in d.index else fallback
        return v if pd.notna(v) else fallback

    c1, c2, c3 = st.columns(3)
    with c1:
        data_default = date.today()
        if d is not None and _val("data"):
            try:
                data_default = date.fromisoformat(str(_val("data"))[:10])
            except Exception:
                pass
        st.date_input("Data *", value=data_default, key=f"{key_prefix}_data")
    with c2:
        tipo_idx = 0
        if d is not None and _val("tipo") == "Saída":
            tipo_idx = 1
        st.selectbox("Tipo *", ["Entrada", "Saída"], index=tipo_idx, key=f"{key_prefix}_tipo")
    with c3:
        st.number_input("Valor (R$) *", min_value=0.01, value=float(_val("valor", 0.0) or 0.01),
                        step=0.01, format="%.2f", key=f"{key_prefix}_valor")

    st.text_input("Descrição *", value=_val("descricao", ""), key=f"{key_prefix}_descricao")

    c4, c5 = st.columns(2)
    cat_opts = [""] + list(cat_map.values())
    with c4:
        cat_default = _val("categoria", "")
        cat_idx = cat_opts.index(cat_default) if cat_default in cat_opts else 0
        st.selectbox("Categoria", cat_opts, index=cat_idx, key=f"{key_prefix}_categoria")
    with c5:
        cc_opts = [""] + list(cc_map.values())
        cc_default = _val("centro_custo", "")
        cc_idx = cc_opts.index(cc_default) if cc_default in cc_opts else 0
        st.selectbox("Centro de Custo", cc_opts, index=cc_idx, key=f"{key_prefix}_cc")

    c6, c7 = st.columns(2)
    with c6:
        fp_opts = [""] + list(fp_map.values())
        fp_default = _val("forma_pagamento", "")
        fp_idx = fp_opts.index(fp_default) if fp_default in fp_opts else 0
        st.selectbox("Forma de Pagamento", fp_opts, index=fp_idx, key=f"{key_prefix}_fp")
    with c7:
        inst_opts = [""] + list(inst_map.values())
        inst_default = _val("instituicao", "")
        inst_idx = inst_opts.index(inst_default) if inst_default in inst_opts else 0
        st.selectbox("Instituição Financeira", inst_opts, index=inst_idx, key=f"{key_prefix}_inst")

    c8, c9 = st.columns(2)
    with c8:
        cli_opts = [""] + list(cli_map.values())
        cli_default = _val("cliente", "")
        cli_idx = cli_opts.index(cli_default) if cli_default in cli_opts else 0
        st.selectbox("Cliente", cli_opts, index=cli_idx, key=f"{key_prefix}_cliente")
    with c9:
        forn_opts = [""] + list(forn_map.values())
        forn_default = _val("fornecedor", "")
        forn_idx = forn_opts.index(forn_default) if forn_default in forn_opts else 0
        st.selectbox("Fornecedor", forn_opts, index=forn_idx, key=f"{key_prefix}_fornecedor")

    c10, c11 = st.columns(2)
    with c10:
        status_opts = ["Pago", "Pendente", "Cancelado"]
        st_default = _val("status", "Pago")
        st_idx = status_opts.index(st_default) if st_default in status_opts else 0
        st.selectbox("Status", status_opts, index=st_idx, key=f"{key_prefix}_status")
    with c11:
        cart_opts = [""] + list(cart_map.values())
        st.selectbox("Cartão de Crédito", cart_opts, key=f"{key_prefix}_cartao")

    st.text_area("Observação", value=_val("observacao", ""), key=f"{key_prefix}_obs", height=80)


def _collect_form(key_prefix, cat_map, cc_map, fp_map, inst_map, cli_map, forn_map, cart_map) -> dict | None:
    ss = st.session_state

    def _get(k):
        return ss.get(f"{key_prefix}_{k}")

    descricao = _get("descricao")
    valor     = _get("valor")
    data      = _get("data")
    tipo      = _get("tipo")

    if not descricao or not valor or not data:
        st.warning("Preencha os campos obrigatórios: Data, Tipo, Valor e Descrição.")
        return None

    def _resolve(name_val, name_map) -> int | None:
        rev_map = {v: k for k, v in name_map.items()}
        return rev_map.get(name_val)

    cat_nome   = _get("categoria")
    cc_nome    = _get("cc")
    fp_nome    = _get("fp")
    inst_nome  = _get("inst")
    cli_nome   = _get("cliente")
    forn_nome  = _get("fornecedor")
    cart_nome  = _get("cartao")

    return {
        "data":               str(data),
        "descricao":          descricao,
        "valor":              float(valor),
        "tipo":               tipo,
        "categoria_id":       _resolve(cat_nome, cat_map),
        "centro_custo_id":    _resolve(cc_nome, cc_map),
        "forma_pagamento_id": _resolve(fp_nome, fp_map),
        "instituicao_id":     _resolve(inst_nome, inst_map),
        "cliente_id":         _resolve(cli_nome, cli_map),
        "fornecedor_id":      _resolve(forn_nome, forn_map),
        "cartao_id":          _resolve(cart_nome, cart_map),
        "status":             _get("status") or "Pago",
        "observacao":         _get("obs") or "",
    }
