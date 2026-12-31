"""Data Show — Netflix-Style Finance & Insurance Report Template Catalog & Agentic Router (DEM-017).

Provides 6 institutional-grade, animated report lenses (simple to complex) for Finance & Insurance
built on Apache ECharts + Framer Motion + TanStack Table, all bound to the exact same governed
Unity Catalog Metric View data without ever fabricating KPIs or mixing raw currencies.
"""

from __future__ import annotations

import unicodedata
from typing import Any

DATA_SHOW_CATALOG: dict[str, dict[str, Any]] = {
    "c-level-boardroom": {
        "id": "c-level-boardroom",
        "name": "Boardroom Executivo (IBCS)",
        "tagline": "Decisão C-Level em 10 segundos: KPIs limpos, combo Receita × Margem e manchete automática.",
        "category": "Executivo",
        "complexity": "Simples",
        "badge": "Data Show • C-Level",
        "engine": "Apache ECharts + Framer Motion",
        "bg": "#050a14",
        "surface": "#0f172a",
        "text": "#f1f5f9",
        "accent": "#38bdf8",
        "border": "#1e293b",
        "visuals": ["KPI Strip IBCS", "Combo Barra+Linha (Receita × Margem %)", "Donut Participação"],
    },
    "finance-pl-waterfall": {
        "id": "finance-pl-waterfall",
        "name": "Ponte Financeira P&L & Margem",
        "tagline": "CFO & Controladoria: Waterfall animado Bruta → Descontos → Líquida + Gauge de Margem vs. Meta.",
        "category": "Finanças / P&L",
        "complexity": "Intermediário",
        "badge": "Data Show • CFO / P&L",
        "engine": "Apache ECharts + TanStack Table",
        "bg": "#061018",
        "surface": "#0d1f2d",
        "text": "#f1f5f9",
        "accent": "#34d399",
        "border": "#164e63",
        "visuals": ["Waterfall P&L Animado", "Gauge Margem Líquida vs. Meta 88%", "Ledger Financeiro CSV"],
    },
    "insurance-underwriting-funnel": {
        "id": "insurance-underwriting-funnel",
        "name": "Seguros: Subscrição, Funil & Risco",
        "tagline": "Diretoria de Seguros & Atuarial: Funil de emissão, Radar de saúde da carteira e eficiência líquida.",
        "category": "Seguros & Atuarial",
        "complexity": "Avançado",
        "badge": "Data Show • Seguros",
        "engine": "Apache ECharts + Framer Motion",
        "bg": "#0b091a",
        "surface": "#171430",
        "text": "#f5f3ff",
        "accent": "#a78bfa",
        "border": "#312e81",
        "visuals": ["Funil Subscrição → Emissão", "Radar Multidimensional de Carteira", "Gauge Eficiência"],
    },
    "operational-command-center": {
        "id": "operational-command-center",
        "name": "Torre de Controle Operacional",
        "tagline": "Operações & Comercial: Bubble/Scatter de outliers (Ticket × Volume × Margem) e matriz interativa.",
        "category": "Operacional",
        "complexity": "Intermediário",
        "badge": "Data Show • Operações",
        "engine": "Apache ECharts + TanStack Table",
        "bg": "#0a0f1c",
        "surface": "#111b31",
        "text": "#f1f5f9",
        "accent": "#f59e0b",
        "border": "#334155",
        "visuals": ["Scatter/Bubble Outliers", "Ticket Médio Horizontal", "Matriz TanStack + CSV"],
    },
    "agentic-financial-copilot": {
        "id": "agentic-financial-copilot",
        "name": "Visão Agêntica Financeira (Auto-Layout)",
        "tagline": "Peça em português: a vitrine seleciona os gráficos ideais, calcula insights reais e expõe o SQL.",
        "category": "Agêntico / IA",
        "complexity": "Dinâmico",
        "badge": "Data Show • Agêntico",
        "engine": "Roteador Agêntico + ECharts + SQL UC",
        "bg": "#050d1a",
        "surface": "#0e1d36",
        "text": "#f0f9ff",
        "accent": "#22d3ee",
        "border": "#0369a1",
        "visuals": ["Auto-Layout por Intenção", "Insights Calculados (Zero Alucinação)", "SQL MEASURE()"],
    },
    "audit-lineage-inspector": {
        "id": "audit-lineage-inspector",
        "name": "Auditoria, Linhagem & Compliance",
        "tagline": "RegTech & Governança: prova de paridade, fonte FX, SQL governado e linhagem DAX → UC YAML 1.1.",
        "category": "Auditoria & Risco",
        "complexity": "Avançado",
        "badge": "Data Show • Auditoria",
        "engine": "TanStack Table + UC Metric View",
        "bg": "#090d16",
        "surface": "#131b2e",
        "text": "#e2e8f0",
        "accent": "#60a5fa",
        "border": "#1e3a5f",
        "visuals": ["Selo de Paridade & FX", "SQL Governado Copiável", "Tabela Linhagem DAX → UC"],
    },
}


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def list_data_show_templates(
    *,
    category: str | None = None,
    complexity: str | None = None,
) -> list[dict[str, Any]]:
    """Return Data Show templates optionally filtered by category and complexity."""
    out: list[dict[str, Any]] = []
    cat_norm = _norm(category) if category and category.lower() not in ("all", "todos", "todas") else None
    cmp_norm = _norm(complexity) if complexity and complexity.lower() not in ("all", "todos", "todas") else None
    for tpl in DATA_SHOW_CATALOG.values():
        if cat_norm and _norm(tpl["category"]) != cat_norm:
            continue
        if cmp_norm and _norm(tpl["complexity"]) != cmp_norm:
            continue
        out.append(dict(tpl))
    return out


def route_agentic_intent(prompt: str) -> dict[str, Any]:
    """Deterministically route a PT-BR/EN business request to the ideal Data Show template."""
    q = _norm(prompt or "")

    rules: list[tuple[str, tuple[str, ...], str]] = [
        (
            "finance-pl-waterfall",
            ("waterfall", "p&l", "dre", "ponte", "desconto", "deduc", "cfo", "controladoria", "margem vs meta"),
            "Selecionado Ponte Financeira P&L & Margem para decompor Receita Bruta → Descontos → Líquida com Gauge de meta.",
        ),
        (
            "insurance-underwriting-funnel",
            ("seguro", "subscric", "atuarial", "sinistr", "funil", "apolice", "proposta", "radar", "risco", "carteira"),
            "Selecionado Seguros: Subscrição, Funil & Risco para análise de conversão, radar multidimensional e eficiência.",
        ),
        (
            "operational-command-center",
            ("operacion", "outlier", "anomalia", "dispers", "scatter", "bubble", "ticket", "comercial", "torre"),
            "Selecionado Torre de Controle Operacional com Scatter/Bubble de outliers e matriz interativa ordenável.",
        ),
        (
            "audit-lineage-inspector",
            ("audit", "linhagem", "lineage", "dax", "sql", "compliance", "governanc", "paridade", "yaml"),
            "Selecionado Auditoria, Linhagem & Compliance exibindo SQL governado MEASURE() e rastreabilidade DAX → UC.",
        ),
        (
            "c-level-boardroom",
            ("executivo", "c-level", "diretoria", "board", "resumo", "simples", "visao geral"),
            "Selecionado Boardroom Executivo (IBCS) com KPIs enxutos, combo Receita × Margem e manchete executiva.",
        ),
    ]

    for tpl_id, keywords, rationale in rules:
        matched = [kw for kw in keywords if kw in q]
        if matched:
            return {
                "template_id": tpl_id,
                "template": dict(DATA_SHOW_CATALOG[tpl_id]),
                "matched_keywords": matched,
                "confidence": "high",
                "rationale": rationale,
            }

    return {
        "template_id": "agentic-financial-copilot",
        "template": dict(DATA_SHOW_CATALOG["agentic-financial-copilot"]),
        "matched_keywords": [],
        "confidence": "default",
        "rationale": "Ativada a Visão Agêntica Financeira (Auto-Layout) combinando narrativa calculada, gráficos e SQL.",
    }
