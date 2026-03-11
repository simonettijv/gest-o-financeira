"""Utility helpers for formatting and constants."""

MESES_PT = [
    "", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
    "Jul", "Ago", "Set", "Out", "Nov", "Dez",
]

MESES_EXTENSO = [
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]

CORES = {
    "teal":   "#2eb6a0",
    "blue":   "#3498db",
    "orange": "#e67e22",
    "red":    "#e74c3c",
    "green":  "#27ae60",
    "purple": "#8e44ad",
    "gray":   "#7f8c8d",
    "dark":   "#1a2b3c",
}

PALETA_GRAFICOS = [
    "#2eb6a0", "#e67e22", "#3498db", "#e74c3c",
    "#27ae60", "#8e44ad", "#f39c12", "#1abc9c",
    "#e91e8c", "#607d8b",
]


def fmt_brl(value: float) -> str:
    """Format a number as BRL currency string."""
    if value is None:
        return "R$ 0,00"
    negative = value < 0
    abs_val = abs(value)
    formatted = f"{abs_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"- R$ {formatted}" if negative else f"R$ {formatted}"


def fmt_pct(value: float, decimals: int = 1) -> str:
    if value is None:
        return "0%"
    return f"{value:.{decimals}f}%"


def card_html(label: str, value: str, color: str = "teal", sub: str = "") -> str:
    """Return HTML for a metric card."""
    bg = CORES.get(color, CORES["teal"])
    sub_html = f"<div class='card-sub'>{sub}</div>" if sub else ""
    return (
        f"<div style='background:{bg};color:white;border-radius:10px;"
        f"padding:1rem 1.2rem;'>"
        f"<div class='card-label'>{label}</div>"
        f"<div class='card-value'>{value}</div>"
        f"{sub_html}</div>"
    )
