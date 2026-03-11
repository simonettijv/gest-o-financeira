"""
Parser de extratos bancários no formato OFX/OFC (Open Financial Exchange).

Suporta:
  - OFX 1.x SGML (usado pela maioria dos bancos brasileiros: Itaú, Bradesco,
    Santander, BB, Caixa, Nubank, Inter, etc.)
  - OFX 2.x XML
  - Arquivos .ofx, .ofc, .qfx

Uso:
    from ofx_parser import parse_ofx_bytes
    transactions = parse_ofx_bytes(file_bytes)
"""

import re
from datetime import datetime


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _normalize_encoding(raw: bytes) -> str:
    """Detecta e decodifica o conteúdo do arquivo."""
    # Tenta detectar charset declarado no header OFX
    for enc in ("utf-8", "latin-1", "cp1252", "iso-8859-1"):
        try:
            text = raw.decode(enc)
            return text
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("latin-1", errors="replace")


def _parse_date(date_str: str) -> str:
    """Converte data OFX (YYYYMMDD ou YYYYMMDDHHMMSS[.xxx][+-tz]) para YYYY-MM-DD."""
    date_str = re.sub(r'[\[\]<>]', '', date_str.strip())
    # Pega apenas os primeiros 8 dígitos
    digits = re.sub(r'[^\d]', '', date_str)[:8]
    if len(digits) == 8:
        try:
            return datetime.strptime(digits, "%Y%m%d").strftime("%Y-%m-%d")
        except ValueError:
            pass
    return date_str[:10]  # fallback: retorna como está


def _clean_value(s: str) -> str:
    """Remove espaços e caracteres de controle."""
    return s.strip().replace("\r", "").replace("\n", "")


def _extract_tag_value(block: str, tag: str) -> str:
    """Extrai o valor de uma tag OFX SGML/XML (leaf node)."""
    # SGML:  <TAG>valor
    # XML:   <TAG>valor</TAG>
    pattern = rf'<{tag}>\s*([^\r\n<]+)'
    m = re.search(pattern, block, re.IGNORECASE)
    if m:
        return _clean_value(m.group(1))
    return ""


def _parse_amount(amount_str: str) -> float:
    """Converte string de valor OFX para float. OFX usa ponto decimal."""
    amount_str = _clean_value(amount_str).replace(",", ".")
    try:
        return float(amount_str)
    except ValueError:
        return 0.0


# ─── Tipo OFX → tipo interno ──────────────────────────────────────────────────

_OFX_TRNTYPE_MAP = {
    # Entradas
    "CREDIT":    "Entrada",
    "DEP":       "Entrada",
    "DIRECTDEP": "Entrada",
    "INT":       "Entrada",
    "DIV":       "Entrada",
    "SRVCHG":    "Saída",
    # Saídas
    "DEBIT":     "Saída",
    "CHECK":     "Saída",
    "PAYMENT":   "Saída",
    "CASH":      "Saída",
    "DIRECTDEBIT": "Saída",
    "REPEATPMT": "Saída",
    "XFER":      None,   # transferência — será determinada pelo sinal do valor
    "OTHER":     None,
    "ATM":       None,
    "POS":       "Saída",
    "FEE":       "Saída",
}


def _trntype_to_tipo(trntype: str, amount: float) -> str:
    mapped = _OFX_TRNTYPE_MAP.get(trntype.upper())
    if mapped:
        return mapped
    # Fallback: positivo = Entrada, negativo = Saída
    return "Entrada" if amount >= 0 else "Saída"


# ─── Extração do banco declarado no OFX ───────────────────────────────────────

def _extract_bank_info(content: str) -> dict:
    """Extrai informações da conta declaradas no OFX."""
    info = {}
    for tag, key in [
        ("FI>NAME", "banco"),
        ("ORG",    "banco"),
        ("ACCTID", "conta"),
        ("BANKID", "agencia"),
    ]:
        val = _extract_tag_value(content, tag.split(">")[-1])
        if val and key not in info:
            info[key] = val
    # Também tenta <FI> bloco
    fi_match = re.search(r'<FI>(.*?)</FI>', content, re.IGNORECASE | re.DOTALL)
    if not fi_match:
        fi_match = re.search(r'<FI>(.*?)(?=<BANKACCTFROM|<ACCTFROM|<STMTTRNRS)', content, re.IGNORECASE | re.DOTALL)
    if fi_match:
        fi_block = fi_match.group(1)
        name_val = _extract_tag_value(fi_block, "ORG") or _extract_tag_value(fi_block, "NAME")
        if name_val:
            info["banco"] = name_val
    return info


# ─── Parser principal ─────────────────────────────────────────────────────────

def parse_ofx_bytes(raw_bytes: bytes) -> dict:
    """
    Faz o parse de um arquivo OFX em bytes.

    Retorna:
        {
          "transactions": [
              {
                "data":      "YYYY-MM-DD",
                "descricao": "...",
                "valor":     float (sempre positivo),
                "tipo":      "Entrada" | "Saída",
                "fitid":     "...",
                "trntype":   "CREDIT" | "DEBIT" | ...,
                "memo":      "...",
              }, ...
          ],
          "banco":  "Nome do banco (se detectado)",
          "conta":  "Número da conta",
          "total":  int,
          "errors": [],
        }
    """
    content = _normalize_encoding(raw_bytes)
    result = {
        "transactions": [],
        "banco":  "",
        "conta":  "",
        "total":  0,
        "errors": [],
    }

    # Informações da conta
    bank_info = _extract_bank_info(content)
    result["banco"] = bank_info.get("banco", "")
    result["conta"] = bank_info.get("conta", "")

    # Encontra todos os blocos <STMTTRN>...</STMTTRN>
    # OFX 1.x SGML: a tag de fechamento pode não existir — usamos dois padrões
    blocks = re.findall(
        r'<STMTTRN>(.*?)</STMTTRN>',
        content,
        re.IGNORECASE | re.DOTALL,
    )

    if not blocks:
        # Fallback para SGML sem tag de fechamento:
        # cada STMTTRN vai até o próximo <STMTTRN> ou </BANKTRANLIST>
        blocks = re.split(
            r'<STMTTRN>',
            content,
            flags=re.IGNORECASE,
        )[1:]
        # Corta em </STMTTRN>, <STMTTRN ou </BANKTRANLIST>
        cleaned = []
        for b in blocks:
            end = re.search(r'</STMTTRN>|<STMTTRN|</BANKTRANLIST>', b, re.IGNORECASE)
            cleaned.append(b[: end.start()] if end else b)
        blocks = cleaned

    transactions = []
    for block in blocks:
        trntype  = _extract_tag_value(block, "TRNTYPE")
        dtposted = _extract_tag_value(block, "DTPOSTED")
        trnamt   = _extract_tag_value(block, "TRNAMT")
        fitid    = _extract_tag_value(block, "FITID")
        name     = _extract_tag_value(block, "NAME")
        memo     = _extract_tag_value(block, "MEMO")

        if not trnamt and not dtposted:
            continue  # bloco vazio

        amount = _parse_amount(trnamt)
        data   = _parse_date(dtposted) if dtposted else ""
        tipo   = _trntype_to_tipo(trntype, amount)

        # Descrição: preferir MEMO + NAME
        descricao = " – ".join(filter(None, [name, memo])) or trntype or "Lançamento"
        # Limpa caracteres especiais comuns em OFX brasileiro
        descricao = re.sub(r'\s+', ' ', descricao).strip()

        transactions.append({
            "data":      data,
            "descricao": descricao,
            "valor":     abs(amount),
            "tipo":      tipo,
            "fitid":     fitid,
            "trntype":   trntype.upper() if trntype else "",
            "memo":      memo,
        })

    result["transactions"] = transactions
    result["total"] = len(transactions)
    return result


def parse_ofx_file(uploaded_file) -> dict:
    """
    Wrapper para uso com Streamlit UploadedFile.
    uploaded_file: objeto retornado por st.file_uploader
    """
    raw = uploaded_file.read()
    return parse_ofx_bytes(raw)
