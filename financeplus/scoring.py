from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

from .utils import parse_float


@dataclass
class ScoreResult:
    score: float
    rating: str
    pd_indicativa: float
    semaforo: str
    fido_suggerito: float
    giudizio: str
    punti_forza: list[str]
    criticita: list[str]
    suggerimenti: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def calculate_score(payload: dict[str, Any]) -> ScoreResult:
    fatturato = parse_float(payload.get("fatturato"))
    ebitda = parse_float(payload.get("ebitda"))
    utile = parse_float(payload.get("utile"))
    patrimonio = parse_float(payload.get("patrimonio_netto"))
    debiti = parse_float(payload.get("debiti_finanziari"))
    utilizzo_cr = parse_float(payload.get("utilizzo_cr_pct"))
    scaduti_sconfini = parse_float(payload.get("scaduti_sconfini"))
    importo = parse_float(payload.get("importo_richiesto"))

    score = 60.0

    if fatturato > 0:
        ebitda_margin = ebitda / fatturato * 100
        utile_margin = utile / fatturato * 100
        score += clamp(ebitda_margin, -12, 25) * 0.75
        score += clamp(utile_margin, -10, 15) * 0.45
    else:
        ebitda_margin = 0.0
        utile_margin = 0.0
        score -= 15

    leverage = debiti / max(ebitda, 1) if ebitda > 0 else 9.9
    score -= clamp(leverage - 2.5, 0, 8) * 4.2
    score += clamp(patrimonio / max(debiti, 1), 0, 2) * 6.0
    score -= clamp(utilizzo_cr - 75, 0, 60) * 0.35
    score -= min(20, scaduti_sconfini / max(fatturato, 1) * 110)
    if importo > 0 and fatturato > 0:
        score -= clamp(importo / fatturato * 100 - 25, 0, 100) * 0.08

    score = round(clamp(score, 0, 100), 1)

    if score >= 82:
        rating, pd, semaforo, giudizio = "A", 1.2, "Verde", "Alta finanziabilità"
    elif score >= 70:
        rating, pd, semaforo, giudizio = "BBB", 2.8, "Verde", "Buona finanziabilità"
    elif score >= 58:
        rating, pd, semaforo, giudizio = "BB", 5.5, "Giallo", "Finanziabilità media"
    elif score >= 45:
        rating, pd, semaforo, giudizio = "B", 9.5, "Arancione", "Finanziabilità medio-bassa"
    else:
        rating, pd, semaforo, giudizio = "CCC", 18.0, "Rosso", "Profilo critico"

    capienza_teorica = max(0.0, fatturato * 0.18 - debiti * 0.08)
    fido = round(max(0.0, min(importo or capienza_teorica, capienza_teorica) * (score / 100)), 2)

    punti_forza: list[str] = []
    criticita: list[str] = []
    suggerimenti: list[str] = []

    if ebitda_margin >= 8:
        punti_forza.append("Marginalità EBITDA positiva e leggibile in istruttoria bancaria.")
    else:
        criticita.append("Marginalità operativa da rafforzare o da spiegare con normalizzazioni gestionali.")

    if patrimonio >= debiti * 0.25:
        punti_forza.append("Patrimonio netto coerente rispetto all'indebitamento finanziario.")
    else:
        criticita.append("Capitalizzazione limitata rispetto ai debiti finanziari.")

    if utilizzo_cr <= 75:
        punti_forza.append("Utilizzo Centrale Rischi sotto soglia prudenziale del 75%.")
    else:
        criticita.append("Utilizzo CR elevato: riduce elasticità e percezione bancaria.")

    if scaduti_sconfini > 0:
        criticita.append("Sono presenti scaduti/sconfini da riconciliare prima dell'invio del dossier.")

    suggerimenti.extend([
        "Allegare bilanci, visura, CR aggiornata, estratti conto e dettaglio debiti finanziari.",
        "Preparare relazione banca-ready con finalità, fonti dati, rimborso e mitiganti.",
        "Ridurre o spiegare utilizzi elevati, scaduti, insoluti o picchi di esposizione.",
        "Evidenziare continuità ricavi, commesse, contratti e marginalità prospettica.",
    ])

    return ScoreResult(
        score=score,
        rating=rating,
        pd_indicativa=pd,
        semaforo=semaforo,
        fido_suggerito=fido,
        giudizio=giudizio,
        punti_forza=punti_forza,
        criticita=criticita,
        suggerimenti=suggerimenti,
    )


def analyze_cr_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cleaned: list[dict[str, float | str]] = []
    for row in rows:
        mese = str(row.get("mese") or row.get("Mese") or "").strip()
        if not mese:
            continue
        accordato = parse_float(row.get("accordato") or row.get("Accordato"))
        utilizzato = parse_float(row.get("utilizzato") or row.get("Utilizzato"))
        scaduti = parse_float(row.get("scaduti") or row.get("Scaduti"))
        sofferenze = parse_float(row.get("sofferenze") or row.get("Sofferenze"))
        sconfini = parse_float(row.get("sconfini") or row.get("Sconfini"))
        utilizzo_pct = utilizzato / accordato * 100 if accordato > 0 else 0
        cleaned.append({
            "mese": mese,
            "accordato": accordato,
            "utilizzato": utilizzato,
            "utilizzo_pct": round(utilizzo_pct, 1),
            "scaduti": scaduti,
            "sofferenze": sofferenze,
            "sconfini": sconfini,
        })

    if not cleaned:
        return {
            "rows": [],
            "mesi_analizzati": 0,
            "utilizzo_medio_pct": 0,
            "score_cr": 50,
            "esito": "Dati non sufficienti",
            "criticita": ["Non sono presenti dati CR leggibili."],
        }

    avg_use = sum(float(r["utilizzo_pct"]) for r in cleaned) / len(cleaned)
    last = cleaned[-1]
    sconfini_tot = sum(float(r["sconfini"]) for r in cleaned)
    scaduti_tot = sum(float(r["scaduti"]) for r in cleaned)
    soff_tot = sum(float(r["sofferenze"]) for r in cleaned)
    accordato_last = max(float(last["accordato"]), 1.0)

    score = 85 - max(0, avg_use - 75) * 0.7
    score -= min(25, sconfini_tot / accordato_last * 100)
    score -= min(20, scaduti_tot / accordato_last * 100)
    score -= min(35, soff_tot / accordato_last * 200)
    score = round(clamp(score, 0, 100), 1)

    if score >= 70:
        esito = "Adeguato"
    elif score >= 55:
        esito = "Da monitorare"
    else:
        esito = "Critico"

    criticita: list[str] = []
    if avg_use > 75:
        criticita.append("Utilizzo medio superiore al 75%.")
    if sconfini_tot > 0:
        criticita.append("Presenza di sconfini nel periodo.")
    if scaduti_tot > 0:
        criticita.append("Presenza di scaduti nel periodo.")
    if soff_tot > 0:
        criticita.append("Presenza di sofferenze: criticità molto rilevante.")
    if not criticita:
        criticita.append("Nessuna anomalia primaria rilevata dai dati inseriti.")

    return {
        "rows": cleaned,
        "mesi_analizzati": len(cleaned),
        "utilizzo_medio_pct": round(avg_use, 1),
        "accordato_ultimo": float(last["accordato"]),
        "utilizzato_ultimo": float(last["utilizzato"]),
        "sconfini_totali": sconfini_tot,
        "scaduti_totali": scaduti_tot,
        "sofferenze_totali": soff_tot,
        "score_cr": score,
        "esito": esito,
        "criticita": criticita,
    }
