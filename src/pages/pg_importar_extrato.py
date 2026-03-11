import streamlit as st
import pandas as pd
from datetime import date

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ofx_parser import parse_ofx_file
from database import (
    fetch_all, get_existing_fitids, import_lancamentos_from_ofx,
    get_regras_categorizacao, insert_regra_categorizacao, hard_delete,
    fetch_df
)
from utils import fmt_brl


# ─── Session helpers ──────────────────────────────────────────────────────────

def _ss(key, default=None):
    return st.session_state.get(key, default)


def _reset_import():
    for k in ["ofx_result", "ofx_rows", "ofx_inst_id"]:
        if k in st.session_state:
            del st.session_state[k]


# ─── Render ───────────────────────────────────────────────────────────────────

def render():
    st.markdown(
        "<h2 style='color:#1a2b3c;margin-bottom:0'>📥 Importar Extrato Bancário (OFX)</h2>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='color:#555;margin-top:2px;'>Exporta o extrato do seu banco no formato "
        "<b>OFX / OFC</b> e faça o upload aqui. O sistema importará as transações "
        "automaticamente, detectando duplicatas e categorizando pelos seus critérios.</p>",
        unsafe_allow_html=True,
    )

    tabs = st.tabs(["📤 Importar Extrato", "🤖 Regras de Categorização Automática"])

    # ── Tab 1 – Import ────────────────────────────────────────────────────────
    with tabs[0]:
        _render_import_tab()

    # ── Tab 2 – Auto-categorization rules ────────────────────────────────────
    with tabs[1]:
        _render_regras_tab()


# ─── Import tab ───────────────────────────────────────────────────────────────

def _render_import_tab():
    df_inst = fetch_all("instituicoes_financeiras")
    df_cat  = fetch_all("categorias")
    cat_map = dict(zip(df_cat["id"].tolist(), df_cat["nome"].tolist())) if not df_cat.empty else {}

    # ── Step 1: upload + institution ─────────────────────────────────────────
    st.markdown("<div class='section-title'>1️⃣ Selecione o arquivo e a conta</div>", unsafe_allow_html=True)

    col_up, col_inst = st.columns([2, 2])
    with col_up:
        uploaded = st.file_uploader(
            "Arquivo OFX / OFC / QFX",
            type=["ofx", "ofc", "qfx"],
            key="ofx_upload",
            help="Exporte o extrato no aplicativo/internet banking do seu banco no formato OFX.",
        )
    with col_inst:
        if df_inst.empty:
            st.warning("Cadastre ao menos uma Instituição Financeira antes de importar.")
            return
        inst_opts = df_inst["nome"].tolist()
        sel_inst  = st.selectbox("Conta / Instituição Financeira *", inst_opts, key="ofx_inst_sel")
        inst_id   = int(df_inst.loc[df_inst["nome"] == sel_inst, "id"].iloc[0])

    if uploaded is None:
        _how_to_export()
        return

    # Parse only once per upload
    if _ss("ofx_result") is None or _ss("ofx_upload_name") != uploaded.name:
        with st.spinner("Lendo arquivo OFX…"):
            result = parse_ofx_file(uploaded)
        st.session_state["ofx_result"]      = result
        st.session_state["ofx_upload_name"] = uploaded.name
        st.session_state["ofx_rows"]        = None  # reset preview

    result = st.session_state["ofx_result"]

    if result["total"] == 0:
        st.error("Nenhuma transação encontrada no arquivo. Verifique se o arquivo é um extrato OFX válido.")
        if result["errors"]:
            st.code("\n".join(result["errors"]))
        return

    # ── Step 2: preview ───────────────────────────────────────────────────────
    st.markdown("<div class='section-title'>2️⃣ Pré-visualização e Categorização</div>", unsafe_allow_html=True)

    # Info de banco detectado
    if result["banco"] or result["conta"]:
        info_parts = []
        if result["banco"]:
            info_parts.append(f"**Banco detectado:** {result['banco']}")
        if result["conta"]:
            info_parts.append(f"**Conta:** {result['conta']}")
        st.info("  |  ".join(info_parts))

    existing_fitids = get_existing_fitids()
    transactions = result["transactions"]

    # Mark duplicates
    for t in transactions:
        t["_duplicata"] = bool(t.get("fitid") and t["fitid"] in existing_fitids)

    total    = len(transactions)
    duplic   = sum(1 for t in transactions if t["_duplicata"])
    novos    = total - duplic

    c1, c2, c3 = st.columns(3)
    with c1: st.metric("Total no arquivo", total)
    with c2: st.metric("Novos (a importar)", novos)
    with c3: st.metric("Duplicatas (já existem)", duplic)

    # Build editable preview dataframe
    cat_opts = ["(sem categoria)"] + list(cat_map.values())
    rev_cat  = {"(sem categoria)": None, **{v: k for k, v in cat_map.items()}}

    # Apply auto-categorization rules for preview
    from database import apply_regras
    rows_for_preview = []
    for t in transactions:
        auto_cat_id = apply_regras(t["descricao"], t["tipo"])
        auto_cat    = cat_map.get(auto_cat_id, "(sem categoria)") if auto_cat_id else "(sem categoria)"
        rows_for_preview.append({
            "✅ Importar": not t["_duplicata"],
            "Data":        t["data"],
            "Tipo":        t["tipo"],
            "Valor (R$)":  fmt_brl(t["valor"]),
            "_valor_raw":  t["valor"],
            "Descrição":   t["descricao"],
            "_fitid":      t.get("fitid", ""),
            "_duplicata":  t["_duplicata"],
            "Categoria":   auto_cat,
            "Status": "Pago",
        })

    df_preview = pd.DataFrame(rows_for_preview)

    st.markdown(
        "<small style='color:#888'>Itens marcados em <b>cinza</b> = já existem no sistema e serão ignorados. "
        "Você pode desmarcar qualquer item para não importá-lo.</small>",
        unsafe_allow_html=True,
    )

    # ── Editable table ────────────────────────────────────────────────────────
    edited = st.data_editor(
        df_preview[["✅ Importar", "Data", "Tipo", "Valor (R$)", "Descrição", "Categoria", "Status"]],
        use_container_width=True,
        hide_index=True,
        disabled=["Data", "Tipo", "Valor (R$)", "Descrição"],
        column_config={
            "✅ Importar": st.column_config.CheckboxColumn("Importar?", default=True),
            "Categoria": st.column_config.SelectboxColumn(
                "Categoria", options=cat_opts, required=False
            ),
            "Status": st.column_config.SelectboxColumn(
                "Status", options=["Pago", "Pendente", "Cancelado"], required=True
            ),
        },
        key="ofx_editor",
    )

    # ── Bulk options ──────────────────────────────────────────────────────────
    with st.expander("⚙️ Opções em lote"):
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            bulk_cat = st.selectbox("Aplicar categoria a todos os selecionados", cat_opts, key="ofx_bulk_cat")
        with col_b:
            bulk_status = st.selectbox("Aplicar status a todos", ["Pago", "Pendente"], key="ofx_bulk_status")
        with col_c:
            st.markdown("<br>", unsafe_allow_html=True)
            apply_bulk = st.button("Aplicar em lote", key="ofx_bulk_apply")
        if apply_bulk:
            st.info("Selecione 'Importar' nas linhas desejadas e o lote será aplicado ao confirmar import.")

    # ── Confirm import ────────────────────────────────────────────────────────
    st.markdown("<div class='section-title'>3️⃣ Confirmar Importação</div>", unsafe_allow_html=True)

    selected_count = int(edited["✅ Importar"].sum())
    st.markdown(f"**{selected_count}** lançamento(s) serão importados para **{sel_inst}**.")

    if st.button("✅ Importar Lançamentos Selecionados", type="primary", key="ofx_confirm"):
        if selected_count == 0:
            st.warning("Nenhum lançamento selecionado para importação.")
        else:
            rows_to_import = []
            for i, row_edited in edited.iterrows():
                if not row_edited["✅ Importar"]:
                    continue
                orig   = df_preview.iloc[i]
                cat_nm = row_edited["Categoria"]
                cat_id = rev_cat.get(cat_nm)
                rows_to_import.append({
                    "data":           orig["Data"],
                    "descricao":      orig["Descrição"],
                    "valor":          orig["_valor_raw"],
                    "tipo":           orig["Tipo"],
                    "fitid":          orig["_fitid"],
                    "status":         row_edited["Status"],
                    "instituicao_id": inst_id,
                    "categoria_id":   cat_id,
                    "observacao":     "Importado via OFX",
                })

            imported, skipped = import_lancamentos_from_ofx(rows_to_import)
            st.success(f"✅ {imported} lançamento(s) importado(s) com sucesso! {skipped} duplicata(s) ignorada(s).")
            _reset_import()
            st.rerun()

    # Cancel
    if st.button("🗑️ Cancelar e limpar", key="ofx_cancel"):
        _reset_import()
        st.rerun()


# ─── Auto-categorization rules tab ───────────────────────────────────────────

def _render_regras_tab():
    st.markdown(
        "<p style='color:#555;'>Defina palavras-chave que aparecem na descrição do lançamento "
        "e o sistema atribuirá automaticamente a categoria correspondente durante a importação.</p>",
        unsafe_allow_html=True,
    )

    df_cat  = fetch_all("categorias")
    cat_map = dict(zip(df_cat["id"].tolist(), df_cat["nome"].tolist())) if not df_cat.empty else {}
    cat_opts = list(cat_map.values())

    df_regras = get_regras_categorizacao()

    st.markdown("<div class='section-title'>Regras Cadastradas</div>", unsafe_allow_html=True)
    if not df_regras.empty:
        st.dataframe(
            df_regras[["id", "palavra_chave", "categoria", "tipo"]].rename(
                columns={"id": "ID", "palavra_chave": "Palavra-chave",
                         "categoria": "Categoria", "tipo": "Tipo (Entrada/Saída/Todos)"}
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhuma regra cadastrada. Adicione abaixo para começar.")

    st.markdown("<div class='section-title'>Adicionar Nova Regra</div>", unsafe_allow_html=True)
    with st.form("form_regra"):
        c1, c2, c3 = st.columns(3)
        with c1:
            palavra = st.text_input(
                "Palavra-chave *",
                placeholder="ex: UBER, MERCADO, SALARIO",
                help="Não diferencia maiúsculas/minúsculas. A palavra deve conter na descrição do lançamento.",
                key="regra_palavra",
            )
        with c2:
            cat_sel = st.selectbox("Categoria *", cat_opts, key="regra_cat")
        with c3:
            tipo_sel = st.selectbox(
                "Aplicar para",
                ["Entrada e Saída", "Apenas Entrada", "Apenas Saída"],
                key="regra_tipo",
            )
        submitted = st.form_submit_button("💾 Salvar Regra", type="primary")
        if submitted:
            if not palavra.strip():
                st.warning("Informe a palavra-chave.")
            elif not cat_sel:
                st.warning("Selecione uma categoria.")
            else:
                rev_cat = {v: k for k, v in cat_map.items()}
                tipo_map = {
                    "Entrada e Saída": None,
                    "Apenas Entrada": "Entrada",
                    "Apenas Saída": "Saída",
                }
                insert_regra_categorizacao(
                    palavra.strip(),
                    rev_cat[cat_sel],
                    tipo_map[tipo_sel],
                )
                st.success(f"Regra '{palavra}' → '{cat_sel}' salva!")
                st.rerun()

    # Delete rule
    if not df_regras.empty:
        st.markdown("<div class='section-title'>Excluir Regra</div>", unsafe_allow_html=True)
        del_id = st.number_input("ID da regra", min_value=1, step=1, key="regra_del_id")
        if st.button("🗑️ Excluir", key="regra_del_btn"):
            hard_delete("regras_categorizacao", int(del_id))
            st.success("Regra excluída.")
            st.rerun()


# ─── How-to guide ─────────────────────────────────────────────────────────────

def _how_to_export():
    st.markdown("<div class='section-title'>Como exportar o extrato OFX do seu banco</div>", unsafe_allow_html=True)
    bancos = {
        "🟠 Itaú": "Internet Banking → Extrato → Exportar → Formato OFX",
        "🔵 Bradesco": "Internet Banking → Extrato → Salvar Extrato → OFX",
        "🟢 Nubank": "App → Perfil → Exportar extrato → OFX",
        "🔴 Santander": "Internet Banking → Extrato → Baixar extrato → OFX/OFC",
        "🟡 Banco do Brasil": "Internet Banking → Extrato → Salvar como → OFX",
        "🔵 Caixa Econômica": "Internet Banking → Extrato → Exportar → OFX",
        "🟢 Inter": "App / Internet Banking → Extrato → Exportar → OFX",
        "⚫ C6 Bank": "App → Extrato → Exportar → OFX",
        "🟣 PicPay / outros": "Verifique nas configurações de extrato do aplicativo.",
    }
    for banco, instrucao in bancos.items():
        st.markdown(f"**{banco}** — {instrucao}")

    st.markdown(
        "<br><small style='color:#888;'>"
        "💡 <b>Dica:</b> O arquivo terá extensão <code>.ofx</code>, <code>.ofc</code> ou <code>.qfx</code>. "
        "Todos são suportados. Alguns bancos chamam de <i>\"Arquivo para Money\"</i> ou <i>\"Microsoft Money\"</i> — é o mesmo formato.</small>",
        unsafe_allow_html=True,
    )
