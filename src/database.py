import sqlite3
import os
import pandas as pd

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "financeiro.db"
)


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database():
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS empresas (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            nome       TEXT NOT NULL,
            cnpj       TEXT,
            descricao  TEXT,
            ativo      INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS centros_custo (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            nome      TEXT NOT NULL,
            descricao TEXT,
            ativo     INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS categorias (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            nome     TEXT NOT NULL,
            tipo     TEXT NOT NULL,
            pai_id   INTEGER REFERENCES categorias(id),
            nivel    INTEGER DEFAULT 1,
            ativo    INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS formas_pagamento (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            nome  TEXT NOT NULL,
            tipo  TEXT,
            ativo INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS cartoes_credito (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            nome             TEXT NOT NULL,
            bandeira         TEXT,
            limite           REAL DEFAULT 0,
            dia_fechamento   INTEGER,
            dia_vencimento   INTEGER,
            instituicao_id   INTEGER REFERENCES instituicoes_financeiras(id),
            ativo            INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS clientes (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            nome      TEXT NOT NULL,
            cpf_cnpj  TEXT,
            email     TEXT,
            telefone  TEXT,
            ativo     INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS fornecedores (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            nome      TEXT NOT NULL,
            cpf_cnpj  TEXT,
            email     TEXT,
            telefone  TEXT,
            ativo     INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS instituicoes_financeiras (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            nome           TEXT NOT NULL,
            tipo           TEXT,
            agencia        TEXT,
            conta          TEXT,
            saldo_inicial  REAL DEFAULT 0,
            ativo          INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS patrimonio (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            nome              TEXT NOT NULL,
            tipo              TEXT,
            valor_aquisicao   REAL DEFAULT 0,
            data_aquisicao    TEXT,
            depreciacao_anual REAL DEFAULT 0,
            ativo             INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS lancamentos (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            data               TEXT NOT NULL,
            descricao          TEXT NOT NULL,
            valor              REAL NOT NULL,
            tipo               TEXT NOT NULL,
            categoria_id       INTEGER REFERENCES categorias(id),
            subcategoria_id    INTEGER REFERENCES categorias(id),
            centro_custo_id    INTEGER REFERENCES centros_custo(id),
            forma_pagamento_id INTEGER REFERENCES formas_pagamento(id),
            instituicao_id     INTEGER REFERENCES instituicoes_financeiras(id),
            cliente_id         INTEGER REFERENCES clientes(id),
            fornecedor_id      INTEGER REFERENCES fornecedores(id),
            cartao_id          INTEGER REFERENCES cartoes_cedito(id),
            status             TEXT DEFAULT 'Pago',
            parcela_atual      INTEGER DEFAULT 1,
            total_parcelas     INTEGER DEFAULT 1,
            observacao         TEXT,
            fitid              TEXT,
            criado_em          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS regras_categorizacao (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            palavra_chave TEXT NOT NULL,
            categoria_id  INTEGER REFERENCES categorias(id),
            tipo          TEXT,
            ativo         INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS orcamento (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            ano             INTEGER NOT NULL,
            mes             INTEGER NOT NULL,
            categoria_id    INTEGER REFERENCES categorias(id),
            centro_custo_id INTEGER REFERENCES centros_custo(id),
            valor           REAL NOT NULL
        );
        """
    )
    conn.commit()

    # ── Migrations (idempotent) ───────────────────────────────────────────────
    _run_migrations(conn)

    conn.close()
    _seed_defaults()


def _seed_defaults():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM formas_pagamento")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO formas_pagamento (nome, tipo) VALUES (?,?)",
            [
                ("Dinheiro", "À Vista"),
                ("PIX", "À Vista"),
                ("Cartão de Débito", "À Vista"),
                ("Cartão de Crédito", "Crédito"),
                ("Transferência Bancária", "À Vista"),
                ("Boleto", "Boleto"),
                ("Cheque", "Cheque"),
            ],
        )

    cur.execute("SELECT COUNT(*) FROM categorias")
    if cur.fetchone()[0] == 0:
        receitas = [
            "Receita por Prestação de Serviços",
            "Receita por Venda de Produtos",
            "Receita Financeira",
            "Outras Receitas",
        ]
        deducoes = ["ISS", "PIS", "COFINS", "CSLL", "IRPJ", "Outras Deduções"]
        custos = [
            "Custo dos Produtos Vendidos (CPV)",
            "Custo dos Serviços Prestados (CSP)",
            "Custo da Mão de Obra Direta",
        ]
        despesas = [
            "Despesas com Pessoal",
            "Despesas Administrativas",
            "Despesas Comerciais",
            "Despesas Financeiras",
            "Despesas Tributárias",
            "Depreciação e Amortização",
            "Outras Despesas",
        ]
        for n in receitas:
            cur.execute(
                "INSERT INTO categorias (nome, tipo, nivel) VALUES (?,?,1)", (n, "Receita")
            )
        for n in deducoes:
            cur.execute(
                "INSERT INTO categorias (nome, tipo, nivel) VALUES (?,?,1)", (n, "Dedução")
            )
        for n in custos:
            cur.execute(
                "INSERT INTO categorias (nome, tipo, nivel) VALUES (?,?,1)", (n, "Custo")
            )
        for n in despesas:
            cur.execute(
                "INSERT INTO categorias (nome, tipo, nivel) VALUES (?,?,1)", (n, "Despesa")
            )

    conn.commit()
    conn.close()


# ─── Generic helpers ─────────────────────────────────────────────────────────

def fetch_df(query: str, params=None) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(query, conn, params=params or [])
    conn.close()
    return df


def fetch_all(table: str, only_active=True) -> pd.DataFrame:
    where = "WHERE ativo = 1" if only_active else ""
    return fetch_df(f"SELECT * FROM {table} {where} ORDER BY nome")


def insert_record(table: str, data: dict) -> int:
    conn = get_connection()
    cur = conn.cursor()
    keys = ", ".join(data.keys())
    placeholders = ", ".join(["?" for _ in data])
    cur.execute(
        f"INSERT INTO {table} ({keys}) VALUES ({placeholders})", list(data.values())
    )
    conn.commit()
    last_id = cur.lastrowid
    conn.close()
    return last_id


def update_record(table: str, record_id: int, data: dict):
    conn = get_connection()
    cur = conn.cursor()
    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    cur.execute(
        f"UPDATE {table} SET {set_clause} WHERE id = ?",
        list(data.values()) + [record_id],
    )
    conn.commit()
    conn.close()


def delete_record(table: str, record_id: int):
    """Soft-delete."""
    conn = get_connection()
    conn.execute(f"UPDATE {table} SET ativo = 0 WHERE id = ?", (record_id,))
    conn.commit()
    conn.close()


def hard_delete(table: str, record_id: int):
    conn = get_connection()
    conn.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,))
    conn.commit()
    conn.close()


# ─── Migrations ───────────────────────────────────────────────────────────────

def _run_migrations(conn):
    """Safely add new columns / tables to existing databases."""
    cur = conn.cursor()

    # Add fitid to lancamentos (may already exist in new DBs)
    cur.execute("PRAGMA table_info(lancamentos)")
    cols = [row[1] for row in cur.fetchall()]
    if "fitid" not in cols:
        cur.execute("ALTER TABLE lancamentos ADD COLUMN fitid TEXT")

    # Create regras_categorizacao if missing (also created by executescript for new DBs)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS regras_categorizacao (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            palavra_chave TEXT NOT NULL,
            categoria_id  INTEGER REFERENCES categorias(id),
            tipo          TEXT,
            ativo         INTEGER DEFAULT 1
        )
        """
    )
    conn.commit()


# ─── OFX Import helpers ───────────────────────────────────────────────────────

def get_existing_fitids() -> set:
    """Return set of all fitids already imported."""
    df = fetch_df("SELECT fitid FROM lancamentos WHERE fitid IS NOT NULL AND fitid != ''")
    if df.empty:
        return set()
    return set(df["fitid"].tolist())


def get_regras_categorizacao() -> pd.DataFrame:
    return fetch_df(
        """
        SELECT r.id, r.palavra_chave, r.tipo, r.ativo,
               c.nome AS categoria, c.id AS categoria_id
        FROM regras_categorizacao r
        LEFT JOIN categorias c ON r.categoria_id = c.id
        WHERE r.ativo = 1
        ORDER BY r.palavra_chave
        """
    )


def insert_regra_categorizacao(palavra_chave: str, categoria_id: int, tipo: str):
    insert_record(
        "regras_categorizacao",
        {"palavra_chave": palavra_chave.strip().lower(), "categoria_id": categoria_id, "tipo": tipo},
    )


def apply_regras(descricao: str, tipo: str) -> int | None:
    """Return categoria_id if any rule matches the description."""
    regras = get_regras_categorizacao()
    if regras.empty:
        return None
    desc_lower = descricao.lower()
    for _, row in regras.iterrows():
        if row["tipo"] and row["tipo"] != tipo:
            continue
        if str(row["palavra_chave"]) in desc_lower:
            return int(row["categoria_id"]) if row["categoria_id"] else None
    return None


def import_lancamentos_from_ofx(rows: list[dict]) -> tuple[int, int]:
    """
    Insert a list of transaction dicts that came from OFX parsing.
    Returns (imported_count, skipped_duplicates).
    Dicts must have: data, descricao, valor, tipo, status, instituicao_id,
                     fitid (optional), categoria_id (optional).
    """
    existing = get_existing_fitids()
    imported = 0
    skipped  = 0

    for row in rows:
        fitid = row.get("fitid", "")
        if fitid and fitid in existing:
            skipped += 1
            continue

        # Auto-categorize if not already set
        if not row.get("categoria_id"):
            row["categoria_id"] = apply_regras(row.get("descricao", ""), row.get("tipo", ""))

        insert_record("lancamentos", {
            "data":            row["data"],
            "descricao":       row["descricao"],
            "valor":           float(row["valor"]),
            "tipo":            row["tipo"],
            "status":          row.get("status", "Pago"),
            "instituicao_id":  row.get("instituicao_id"),
            "categoria_id":    row.get("categoria_id"),
            "fitid":           fitid or None,
            "observacao":      row.get("observacao", "Importado via OFX"),
        })
        if fitid:
            existing.add(fitid)
        imported += 1

    return imported, skipped


# ─── Report queries ───────────────────────────────────────────────────────────

def get_lancamentos(
    year=None, month=None, tipo=None, status=None, centro_custo_id=None
) -> pd.DataFrame:
    q = """
        SELECT
            l.id, l.data, l.descricao, l.valor, l.tipo, l.status,
            l.parcela_atual, l.total_parcelas, l.observacao,
            c.nome  AS categoria,
            c.tipo  AS categoria_tipo,
            sc.nome AS subcategoria,
            cc.nome AS centro_custo,
            fp.nome AS forma_pagamento,
            if2.nome AS instituicao,
            cl.nome AS cliente,
            fo.nome AS fornecedor
        FROM lancamentos l
        LEFT JOIN categorias              c   ON l.categoria_id       = c.id
        LEFT JOIN categorias              sc  ON l.subcategoria_id    = sc.id
        LEFT JOIN centros_custo           cc  ON l.centro_custo_id    = cc.id
        LEFT JOIN formas_pagamento        fp  ON l.forma_pagamento_id = fp.id
        LEFT JOIN instituicoes_financeiras if2 ON l.instituicao_id    = if2.id
        LEFT JOIN clientes                cl  ON l.cliente_id         = cl.id
        LEFT JOIN fornecedores            fo  ON l.fornecedor_id      = fo.id
        WHERE 1=1
    """
    params = []
    if year:
        q += " AND strftime('%Y', l.data) = ?"
        params.append(str(year))
    if month:
        q += " AND strftime('%m', l.data) = ?"
        params.append(f"{month:02d}")
    if tipo:
        q += " AND l.tipo = ?"
        params.append(tipo)
    if status:
        q += " AND l.status = ?"
        params.append(status)
    if centro_custo_id:
        q += " AND l.centro_custo_id = ?"
        params.append(centro_custo_id)
    q += " ORDER BY l.data DESC, l.id DESC"
    return fetch_df(q, params)


def get_resultado_mensal(year: int) -> pd.DataFrame:
    q = """
        SELECT
            CAST(strftime('%m', l.data) AS INTEGER) AS mes,
            COALESCE(c.tipo, 'Sem Categoria') AS tipo_cat,
            SUM(l.valor) AS total
        FROM lancamentos l
        LEFT JOIN categorias c ON l.categoria_id = c.id
        WHERE strftime('%Y', l.data) = ?
          AND l.status != 'Cancelado'
        GROUP BY mes, tipo_cat
        ORDER BY mes
    """
    return fetch_df(q, [str(year)])


def get_dre_data(year: int) -> pd.DataFrame:
    q = """
        SELECT
            CAST(strftime('%m', l.data) AS INTEGER) AS mes,
            COALESCE(c.nome,  'Sem Categoria') AS categoria,
            COALESCE(c.tipo,  'Sem Categoria') AS tipo_cat,
            COALESCE(c.pai_id, 0)              AS pai_id,
            SUM(l.valor) AS total
        FROM lancamentos l
        LEFT JOIN categorias c ON l.categoria_id = c.id
        WHERE strftime('%Y', l.data) = ?
          AND l.status != 'Cancelado'
        GROUP BY mes, c.id
        ORDER BY mes, c.tipo, c.nome
    """
    return fetch_df(q, [str(year)])


def get_fluxo_mensal(year: int) -> pd.DataFrame:
    q = """
        SELECT
            CAST(strftime('%m', l.data) AS INTEGER) AS mes,
            l.tipo,
            SUM(CASE WHEN l.status = 'Pago'     THEN l.valor ELSE 0 END) AS realizado,
            SUM(CASE WHEN l.status = 'Pendente' THEN l.valor ELSE 0 END) AS previsto
        FROM lancamentos l
        WHERE strftime('%Y', l.data) = ?
        GROUP BY mes, l.tipo
        ORDER BY mes
    """
    return fetch_df(q, [str(year)])


def get_fluxo_diario(year: int, month: int) -> pd.DataFrame:
    q = """
        SELECT
            l.data,
            l.tipo,
            SUM(l.valor) AS total
        FROM lancamentos l
        WHERE strftime('%Y', l.data) = ?
          AND strftime('%m', l.data) = ?
          AND l.status != 'Cancelado'
        GROUP BY l.data, l.tipo
        ORDER BY l.data
    """
    return fetch_df(q, [str(year), f"{month:02d}"])


def get_saldos_instituicoes() -> pd.DataFrame:
    q = """
        SELECT
            i.id,
            i.nome,
            i.tipo,
            i.saldo_inicial,
            COALESCE(SUM(CASE WHEN l.tipo='Entrada' AND l.status='Pago' THEN l.valor ELSE 0 END), 0) AS entradas,
            COALESCE(SUM(CASE WHEN l.tipo='Saída'   AND l.status='Pago' THEN l.valor ELSE 0 END), 0) AS saidas
        FROM instituicoes_financeiras i
        LEFT JOIN lancamentos l ON l.instituicao_id = i.id
        WHERE i.ativo = 1
        GROUP BY i.id
    """
    df = fetch_df(q)
    if not df.empty:
        df["saldo_atual"] = df["saldo_inicial"] + df["entradas"] - df["saidas"]
    return df


def get_conciliacao(year: int, month: int, instituicao_id: int) -> pd.DataFrame:
    q = """
        SELECT
            l.data,
            l.descricao,
            l.tipo,
            l.valor,
            l.status
        FROM lancamentos l
        WHERE strftime('%Y', l.data) = ?
          AND strftime('%m', l.data) = ?
          AND l.instituicao_id = ?
        ORDER BY l.data, l.id
    """
    return fetch_df(q, [str(year), f"{month:02d}", instituicao_id])


def get_top_categorias(year: int, tipo_cat: str, top_n=10) -> pd.DataFrame:
    q = """
        SELECT
            COALESCE(c.nome, 'Sem Categoria') AS categoria,
            SUM(l.valor) AS total
        FROM lancamentos l
        LEFT JOIN categorias c ON l.categoria_id = c.id
        WHERE strftime('%Y', l.data) = ?
          AND c.tipo = ?
          AND l.status != 'Cancelado'
        GROUP BY c.id
        ORDER BY total DESC
        LIMIT ?
    """
    return fetch_df(q, [str(year), tipo_cat, top_n])


def get_receita_por_cliente(year: int, top_n=10) -> pd.DataFrame:
    q = """
        SELECT
            COALESCE(cl.nome, 'Sem Cliente') AS cliente,
            SUM(l.valor) AS total
        FROM lancamentos l
        LEFT JOIN clientes cl ON l.cliente_id = cl.id
        LEFT JOIN categorias c ON l.categoria_id = c.id
        WHERE strftime('%Y', l.data) = ?
          AND l.tipo = 'Entrada'
          AND l.status != 'Cancelado'
        GROUP BY cl.id
        ORDER BY total DESC
        LIMIT ?
    """
    return fetch_df(q, [str(year), top_n])


def get_despesa_por_centro_custo(year: int) -> pd.DataFrame:
    q = """
        SELECT
            COALESCE(cc.nome, 'Sem Centro de Custo') AS centro_custo,
            SUM(l.valor) AS total
        FROM lancamentos l
        LEFT JOIN centros_custo cc ON l.centro_custo_id = cc.id
        LEFT JOIN categorias c ON l.categoria_id = c.id
        WHERE strftime('%Y', l.data) = ?
          AND l.tipo = 'Saída'
          AND l.status != 'Cancelado'
        GROUP BY cc.id
        ORDER BY total DESC
    """
    return fetch_df(q, [str(year)])


def get_orcamento_vs_realizado(year: int) -> pd.DataFrame:
    q_real = """
        SELECT
            CAST(strftime('%m', l.data) AS INTEGER) AS mes,
            COALESCE(c.nome, 'Sem Categoria') AS categoria,
            SUM(l.valor) AS realizado
        FROM lancamentos l
        LEFT JOIN categorias c ON l.categoria_id = c.id
        WHERE strftime('%Y', l.data) = ?
          AND l.status != 'Cancelado'
        GROUP BY mes, c.id
    """
    q_orc = """
        SELECT mes, COALESCE(c.nome,'Sem Categoria') AS categoria, valor AS orcado
        FROM orcamento o
        LEFT JOIN categorias c ON o.categoria_id = c.id
        WHERE ano = ?
    """
    df_real = fetch_df(q_real, [str(year)])
    df_orc = fetch_df(q_orc, [str(year)])
    if df_real.empty and df_orc.empty:
        return pd.DataFrame()
    return pd.merge(df_orc, df_real, on=["mes", "categoria"], how="outer").fillna(0)
