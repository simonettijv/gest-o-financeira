import streamlit as st
import pandas as pd

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import fetch_all, insert_record, update_record, delete_record, hard_delete, fetch_df
from utils import fmt_brl


# ─── Generic CRUD widget ─────────────────────────────────────────────────────

def _crud_table(
    title: str,
    table: str,
    fields: list[dict],
    key: str,
    display_cols: list[str] | None = None,
    col_labels: dict | None = None,
    extra_fk: dict | None = None,  # {"field_name": (df_ref, "id", "nome")}
):
    """
    Renders a full CRUD interface for a simple table.

    fields: list of {"key": "column_name", "label": "Label", "type": "text|number|select",
                      "options": [...], "required": bool}
    """
    st.markdown(f"<div class='section-title'>{title}</div>", unsafe_allow_html=True)

    df = fetch_all(table)

    # Display
    if not df.empty:
        show = df.copy()
        # Replace FK ids with names if extra_fk provided
        if extra_fk:
            for fk_col, (ref_df, ref_id, ref_name) in extra_fk.items():
                if fk_col in show.columns and not ref_df.empty:
                    fk_map = dict(zip(ref_df[ref_id].tolist(), ref_df[ref_name].tolist()))
                    show[fk_col] = show[fk_col].map(fk_map).fillna("–")

        cols_to_show = display_cols or [f["key"] for f in fields if f["key"] in show.columns]
        renamed = {c: (col_labels or {}).get(c, c.replace("_", " ").title()) for c in cols_to_show}
        if "id" in show.columns:
            cols_to_show = ["id"] + [c for c in cols_to_show if c != "id"]
        renamed["id"] = "ID"
        st.dataframe(
            show[cols_to_show].rename(columns=renamed),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("Nenhum registro ainda.")

    # Forms side by side
    col_add, col_edit = st.columns(2)

    with col_add:
        with st.expander("➕ Adicionar Novo", expanded=False):
            with st.form(f"form_add_{key}"):
                form_data = {}
                for f in fields:
                    _render_field(f, f"add_{key}_", form_data, extra_fk)
                if st.form_submit_button("💾 Salvar", type="primary"):
                    payload = _collect_fields(fields, f"add_{key}_", extra_fk)
                    if payload is not None:
                        insert_record(table, payload)
                        st.success("Salvo com sucesso!")
                        st.rerun()

    with col_edit:
        with st.expander("✏️ Editar / Excluir", expanded=False):
            if df.empty:
                st.info("Sem registros para editar.")
            else:
                rec_id = st.number_input("ID do registro", min_value=1, step=1, key=f"edit_id_{key}")
                row = df[df["id"] == rec_id]
                if not row.empty:
                    row_dict = row.iloc[0].to_dict()
                    with st.form(f"form_edit_{key}"):
                        for f in fields:
                            _render_field(f, f"edit_{key}_", {}, extra_fk, default_row=row_dict)
                        c1, c2 = st.columns(2)
                        with c1:
                            upd = st.form_submit_button("💾 Atualizar")
                        with c2:
                            exc = st.form_submit_button("🗑️ Excluir")
                    if upd:
                        payload = _collect_fields(fields, f"edit_{key}_", extra_fk)
                        if payload is not None:
                            update_record(table, int(rec_id), payload)
                            st.success("Atualizado!")
                            st.rerun()
                    if exc:
                        delete_record(table, int(rec_id))
                        st.success("Desativado (soft delete).")
                        st.rerun()
                else:
                    st.warning("ID não encontrado.")


def _render_field(field: dict, prefix: str, form_data: dict, extra_fk, default_row: dict | None = None):
    key_name  = field["key"]
    label     = field["label"]
    ftype     = field.get("type", "text")
    wkey      = f"{prefix}{key_name}"

    default = None
    if default_row:
        default = default_row.get(key_name)

    if ftype == "text":
        st.text_input(label, value=str(default) if default is not None else "", key=wkey)
    elif ftype == "number":
        st.number_input(label, value=float(default) if default is not None else 0.0,
                        step=0.01, format="%.2f", key=wkey)
    elif ftype == "int":
        st.number_input(label, value=int(default) if default is not None else 0,
                        step=1, key=wkey)
    elif ftype == "select":
        opts   = field.get("options", [])
        idx    = opts.index(default) if default in opts else 0
        st.selectbox(label, opts, index=idx, key=wkey)
    elif ftype == "fk":
        # Foreign key select
        if extra_fk and key_name in extra_fk:
            ref_df, ref_id, ref_name = extra_fk[key_name]
            if not ref_df.empty:
                names    = [""] + ref_df[ref_name].tolist()
                fk_map   = dict(zip(ref_df[ref_id].tolist(), ref_df[ref_name].tolist()))
                cur_name = fk_map.get(default, "") if default else ""
                idx      = names.index(cur_name) if cur_name in names else 0
                st.selectbox(label, names, index=idx, key=wkey)
            else:
                st.selectbox(label, [""], key=wkey)
        else:
            st.text_input(label, value="", key=wkey)
    elif ftype == "textarea":
        st.text_area(label, value=str(default) if default is not None else "", key=wkey)


def _collect_fields(fields: list[dict], prefix: str, extra_fk) -> dict | None:
    ss = st.session_state
    payload = {}
    for f in fields:
        key_name = f["key"]
        ftype    = f.get("type", "text")
        wkey     = f"{prefix}{key_name}"
        val       = ss.get(wkey)

        if ftype == "fk":
            if extra_fk and key_name in extra_fk:
                ref_df, ref_id, ref_name = extra_fk[key_name]
                if not ref_df.empty and val:
                    rev = dict(zip(ref_df[ref_name].tolist(), ref_df[ref_id].tolist()))
                    payload[key_name] = rev.get(val)
                else:
                    payload[key_name] = None
            else:
                payload[key_name] = val
        elif ftype == "number":
            payload[key_name] = float(val) if val is not None else 0.0
        elif ftype == "int":
            payload[key_name] = int(val) if val is not None else 0
        else:
            payload[key_name] = str(val) if val is not None else ""

        if f.get("required") and not payload[key_name]:
            st.warning(f"O campo **{f['label']}** é obrigatório.")
            return None

    return payload


# ─── Main render ─────────────────────────────────────────────────────────────

def render():
    st.markdown("<h2 style='color:#1a2b3c;margin-bottom:0'>⚙️ Cadastros</h2>", unsafe_allow_html=True)

    tab_names = [
        "🏷️ Categorias",
        "💳 Formas de Pagamento",
        "🏦 Inst. Financeiras",
        "💳 Cartões de Crédito",
        "📍 Centros de Custo",
        "👤 Clientes",
        "🏭 Fornecedores",
        "🏗️ Patrimônio",
        "🏢 Empresas",
    ]
    tabs = st.tabs(tab_names)

    # ── Categorias ────────────────────────────────────────────────────────────
    with tabs[0]:
        df_cat = fetch_all("categorias")

        # Hierarchy view
        st.markdown("<div class='section-title'>Plano de Categorias</div>", unsafe_allow_html=True)
        if not df_cat.empty:
            pai_map = dict(zip(df_cat["id"].tolist(), df_cat["nome"].tolist()))
            df_view = df_cat[["id", "nome", "tipo", "pai_id", "nivel"]].copy()
            df_view["categoria_pai"] = df_view["pai_id"].map(pai_map).fillna("–")
            st.dataframe(
                df_view[["id", "tipo", "nome", "categoria_pai"]].rename(
                    columns={"id": "ID", "tipo": "Tipo", "nome": "Nome", "categoria_pai": "Categoria Pai"}
                ),
                use_container_width=True, hide_index=True,
            )

        col_add, col_edit = st.columns(2)
        with col_add:
            with st.expander("➕ Nova Categoria", expanded=False):
                with st.form("form_add_cat"):
                    cat_nome = st.text_input("Nome *", key="add_cat_nome")
                    cat_tipo = st.selectbox("Tipo *", ["Receita", "Dedução", "Custo", "Despesa"], key="add_cat_tipo")
                    pai_opts = ["(sem pai)"] + (df_cat["nome"].tolist() if not df_cat.empty else [])
                    cat_pai  = st.selectbox("Categoria Pai", pai_opts, key="add_cat_pai")
                    submitted = st.form_submit_button("💾 Salvar", type="primary")
                    if submitted:
                        if not cat_nome:
                            st.warning("Nome obrigatório.")
                        else:
                            pai_id = None
                            if cat_pai != "(sem pai)" and not df_cat.empty:
                                match = df_cat[df_cat["nome"] == cat_pai]
                                pai_id = int(match["id"].iloc[0]) if not match.empty else None
                            nivel = 2 if pai_id else 1
                            insert_record("categorias", {
                                "nome": cat_nome, "tipo": cat_tipo,
                                "pai_id": pai_id, "nivel": nivel
                            })
                            st.success("Categoria salva!")
                            st.rerun()

        with col_edit:
            with st.expander("🗑️ Excluir Categoria", expanded=False):
                del_cat_id = st.number_input("ID", min_value=1, step=1, key="del_cat_id")
                if st.button("Excluir", key="del_cat_btn"):
                    delete_record("categorias", int(del_cat_id))
                    st.success("Desativada.")
                    st.rerun()

    # ── Formas de Pagamento ───────────────────────────────────────────────────
    with tabs[1]:
        _crud_table(
            "Formas de Pagamento", "formas_pagamento",
            fields=[
                {"key": "nome", "label": "Nome *", "type": "text", "required": True},
                {"key": "tipo", "label": "Tipo", "type": "select",
                 "options": ["À Vista", "Crédito", "Boleto", "Cheque", "Outro"]},
            ],
            key="fp",
            display_cols=["id", "nome", "tipo"],
        )

    # ── Instituições Financeiras ──────────────────────────────────────────────
    with tabs[2]:
        _crud_table(
            "Instituições Financeiras", "instituicoes_financeiras",
            fields=[
                {"key": "nome",          "label": "Nome *",         "type": "text", "required": True},
                {"key": "tipo",          "label": "Tipo",           "type": "select",
                 "options": ["Conta Corrente", "Conta Poupança", "Conta Salário", "Carteira", "Investimento", "Outro"]},
                {"key": "agencia",       "label": "Agência",        "type": "text"},
                {"key": "conta",         "label": "Conta",          "type": "text"},
                {"key": "saldo_inicial", "label": "Saldo Inicial",  "type": "number"},
            ],
            key="inst",
            display_cols=["id", "nome", "tipo", "agencia", "conta", "saldo_inicial"],
        )

    # ── Cartões de Crédito ────────────────────────────────────────────────────
    with tabs[3]:
        df_inst2 = fetch_all("instituicoes_financeiras")
        _crud_table(
            "Cartões de Crédito", "cartoes_credito",
            fields=[
                {"key": "nome",           "label": "Nome *",        "type": "text", "required": True},
                {"key": "bandeira",       "label": "Bandeira",      "type": "select",
                 "options": ["Visa", "Mastercard", "American Express", "Elo", "Hipercard", "Outro"]},
                {"key": "limite",         "label": "Limite (R$)",   "type": "number"},
                {"key": "dia_fechamento", "label": "Dia Fechamento","type": "int"},
                {"key": "dia_vencimento", "label": "Dia Vencimento","type": "int"},
                {"key": "instituicao_id", "label": "Banco/Instituição", "type": "fk"},
            ],
            key="cart",
            display_cols=["id", "nome", "bandeira", "limite", "dia_fechamento", "dia_vencimento"],
            extra_fk={"instituicao_id": (df_inst2, "id", "nome")},
        )

    # ── Centros de Custo ──────────────────────────────────────────────────────
    with tabs[4]:
        _crud_table(
            "Centros de Custo", "centros_custo",
            fields=[
                {"key": "nome",      "label": "Nome *",     "type": "text", "required": True},
                {"key": "descricao", "label": "Descrição",  "type": "textarea"},
            ],
            key="cc",
            display_cols=["id", "nome", "descricao"],
        )

    # ── Clientes ──────────────────────────────────────────────────────────────
    with tabs[5]:
        _crud_table(
            "Clientes", "clientes",
            fields=[
                {"key": "nome",     "label": "Nome *",   "type": "text", "required": True},
                {"key": "cpf_cnpj", "label": "CPF/CNPJ", "type": "text"},
                {"key": "email",    "label": "E-mail",   "type": "text"},
                {"key": "telefone", "label": "Telefone", "type": "text"},
            ],
            key="cli",
            display_cols=["id", "nome", "cpf_cnpj", "email", "telefone"],
        )

    # ── Fornecedores ──────────────────────────────────────────────────────────
    with tabs[6]:
        _crud_table(
            "Fornecedores", "fornecedores",
            fields=[
                {"key": "nome",     "label": "Nome *",   "type": "text", "required": True},
                {"key": "cpf_cnpj", "label": "CPF/CNPJ", "type": "text"},
                {"key": "email",    "label": "E-mail",   "type": "text"},
                {"key": "telefone", "label": "Telefone", "type": "text"},
            ],
            key="forn",
            display_cols=["id", "nome", "cpf_cnpj", "email", "telefone"],
        )

    # ── Patrimônio ────────────────────────────────────────────────────────────
    with tabs[7]:
        _crud_table(
            "Patrimônio", "patrimonio",
            fields=[
                {"key": "nome",               "label": "Descrição *",        "type": "text", "required": True},
                {"key": "tipo",               "label": "Tipo",               "type": "select",
                 "options": ["Imóvel", "Veículo", "Equipamento", "Móvel", "Software", "Outro"]},
                {"key": "valor_aquisicao",    "label": "Valor de Aquisição", "type": "number"},
                {"key": "data_aquisicao",     "label": "Data de Aquisição (YYYY-MM-DD)", "type": "text"},
                {"key": "depreciacao_anual",  "label": "Depreciação Anual (%)", "type": "number"},
            ],
            key="pat",
            display_cols=["id", "nome", "tipo", "valor_aquisicao", "data_aquisicao", "depreciacao_anual"],
            col_labels={"valor_aquisicao": "Valor (R$)", "depreciacao_anual": "Deprec. Anual (%)"},
        )

    # ── Empresas ──────────────────────────────────────────────────────────────
    with tabs[8]:
        _crud_table(
            "Empresas / Negócios", "empresas",
            fields=[
                {"key": "nome",      "label": "Nome / Razão Social *", "type": "text", "required": True},
                {"key": "cnpj",      "label": "CNPJ",                  "type": "text"},
                {"key": "descricao", "label": "Descrição",             "type": "textarea"},
            ],
            key="emp",
            display_cols=["id", "nome", "cnpj", "descricao"],
        )
