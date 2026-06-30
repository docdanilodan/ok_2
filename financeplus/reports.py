from __future__ import annotations

import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .utils import euro, now_iso


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(str(text or "").replace("\n", "<br/>"), style)


def build_client_report_pdf(
    client: dict[str, Any],
    documents: list[dict[str, Any]],
    requests: list[dict[str, Any]],
    scores: list[dict[str, Any]],
    cr_analyses: list[dict[str, Any]],
    report_type: str = "Dossier banca",
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.4 * cm,
        leftMargin=1.4 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )

    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "FPTITLE",
        parent=styles["Title"],
        fontSize=21,
        leading=25,
        textColor=colors.HexColor("#204a9a"),
        spaceAfter=12,
    )
    h2 = ParagraphStyle(
        "FPH2",
        parent=styles["Heading2"],
        fontSize=14,
        leading=17,
        textColor=colors.HexColor("#2f5dbb"),
        spaceBefore=10,
        spaceAfter=6,
    )
    normal = ParagraphStyle(
        "FPNORMAL",
        parent=styles["BodyText"],
        fontSize=9.2,
        leading=12.5,
        textColor=colors.HexColor("#223046"),
    )

    story = []
    story.append(_p(f"FinancePlus 360 - {report_type}", title))
    story.append(_p(f"<b>Cliente:</b> {client.get('ragione_sociale', '')}", normal))
    story.append(_p(
        f"<b>P.IVA:</b> {client.get('partita_iva','')} &nbsp;&nbsp; "
        f"<b>CF:</b> {client.get('codice_fiscale','')} &nbsp;&nbsp; "
        f"<b>PEC:</b> {client.get('pec','')}",
        normal,
    ))
    story.append(_p(f"<b>Banca principale:</b> {client.get('banca','')} &nbsp;&nbsp; <b>Data:</b> {now_iso()}", normal))
    story.append(Spacer(1, 8))

    story.append(_p("1. Sintesi anagrafica", h2))
    story.append(_p(client.get("note") or "Anagrafica cliente presente nel sistema FinancePlus 360.", normal))

    story.append(_p("2. Richieste finanziamento", h2))
    req_rows = [["Tipo", "Importo", "Banca", "Stato"]]
    for r in requests:
        req_rows.append([r.get("tipo", ""), euro(r.get("importo")), r.get("banca", ""), r.get("stato", "")])
    if len(req_rows) == 1:
        req_rows.append(["-", "-", "-", "Nessuna richiesta"])
    t = Table(req_rows, colWidths=[4.2*cm, 3.2*cm, 4.0*cm, 4.0*cm])
    t.setStyle(_table_style())
    story.append(t)

    story.append(_p("3. Documenti archiviati", h2))
    doc_rows = [["Categoria", "Titolo", "Nome file"]]
    for d in documents:
        doc_rows.append([d.get("categoria", ""), d.get("titolo", ""), d.get("file_name", "")])
    if len(doc_rows) == 1:
        doc_rows.append(["-", "-", "Nessun documento"])
    t = Table(doc_rows, colWidths=[3.6*cm, 6.2*cm, 5.6*cm])
    t.setStyle(_table_style())
    story.append(t)

    story.append(_p("4. Scoring / rating", h2))
    if scores:
        s = scores[0]
        score_rows = [
            ["Score", "Rating", "Semaforo", "Fido suggerito"],
            [str(s.get("score", "")), s.get("rating", ""), s.get("semaforo", ""), euro(s.get("fido_suggerito", 0))],
        ]
        t = Table(score_rows, colWidths=[3.6*cm, 3.6*cm, 3.6*cm, 4.8*cm])
        t.setStyle(_table_style())
        story.append(t)
        story.append(Spacer(1, 6))
        for label, key in [("Punti di forza", "punti_forza"), ("Criticità", "criticita"), ("Suggerimenti", "suggerimenti")]:
            values = s.get(key) or []
            story.append(_p(f"<b>{label}:</b> " + "; ".join(values), normal))
    else:
        story.append(_p("Scoring non ancora calcolato.", normal))

    story.append(_p("5. Centrale Rischi", h2))
    if cr_analyses:
        c = cr_analyses[0]
        story.append(_p(
            f"Mesi analizzati: <b>{c.get('mesi_analizzati')}</b>; "
            f"utilizzo medio: <b>{c.get('utilizzo_medio_pct')}%</b>; "
            f"score CR: <b>{c.get('score_cr')}</b>; esito: <b>{c.get('esito')}</b>.",
            normal,
        ))
        story.append(_p("<b>Criticità:</b> " + "; ".join(c.get("criticita", [])), normal))
    else:
        story.append(_p("Analisi CR non ancora inserita.", normal))

    story.append(_p("6. Suggerimento operativo FinancePlus", h2))
    story.append(_p(
        "Costruire un fascicolo banca-ready con anagrafica verificata, documenti societari, bilanci, "
        "Centrale Rischi aggiornata, estratti conto, scoring, relazione finale e richiesta deliberativa. "
        "Per aumentare la finanziabilità occorre anticipare le criticità invece di lasciarle emergere in istruttoria.",
        normal,
    ))

    doc.build(story)
    return buffer.getvalue()


def _table_style() -> TableStyle:
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f5dbb")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d8e1f2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6fb")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ])
