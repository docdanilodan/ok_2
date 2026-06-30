from __future__ import annotations

import io
import json
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from financeplus import APP_NAME, APP_VERSION
from financeplus.reports import build_client_report_pdf
from financeplus.scoring import analyze_cr_rows, calculate_score
from financeplus.storage import StorageError, get_storage_from_streamlit
from financeplus.utils import euro, new_id, now_iso, parse_float, safe_filename


st.set_page_config(
    page_title="FinancePlus 360",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


CSS = """
<style>
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #204a9a, #2f5dbb);
}
[data-testid="stSidebar"] * { color: white !important; }
.block-container { padding-top: 1.4rem; }
.fp-card {
    background: #ffffff;
    border: 1px solid #d8e1f2;
    border-radius: 18px;
    padding: 18px;
    box-shadow: 0 12px 30px rgba(22,44,90,.08);
}
.fp-kpi {
    font-size: 2.1rem;
    font-weight: 800;
    color: #204a9a;
}
.fp-muted { color:#6b778c; }
.fp-badge {
    display:inline-block;
    padding:4px 10px;
    border-radius:999px;
    background:#edf2ff;
    color:#294980;
    font-size:.82rem;
    font-weight:700;
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def storage_resource():
    return get_storage_from_streamlit(st)


def load_state() -> dict[str, list[dict[str, Any]]]:
    try:
        return storage_resource().load_state()
    except Exception as exc:
        st.error(f"Errore caricamento archivio: {exc}")
        return {"clients": [], "documents": [], "requests": [], "scores": [], "cr_analyses": [], "reports": []}


def save_state() -> None:
    try:
        storage_resource().save_state(st.session_state.data)
        st.toast("Archivio salvato", icon="✅")
    except Exception as exc:
        st.error(f"Errore salvataggio archivio: {exc}")


if "data" not in st.session_state:
    st.session_state.data = load_state()


def clients_df() -> pd.DataFrame:
    return pd.DataFrame(st.session_state.data["clients"])


def get_client(client_id: str) -> dict[str, Any] | None:
    return next((c for c in st.session_state.data["clients"] if c["id"] == client_id), None)


def client_options() -> dict[str, str]:
    return {c["id"]: c.get("ragione_sociale", "Senza nome") for c in st.session_state.data["clients"]}


def require_client() -> bool:
    if not st.session_state.data["clients"]:
        st.warning("Inserisci prima almeno un cliente nella pagina Clienti 360.")
        return False
    return True


def save_uploaded_document(client_id: str, categoria: str, titolo: str, uploaded_file, descrizione: str) -> None:
    client = get_client(client_id)
    if not client:
        st.error("Cliente non trovato.")
        return

    file_bytes = uploaded_file.getvalue()
    stamp = now_iso().replace(":", "").replace(" ", "_")
    filename = safe_filename(uploaded_file.name)
    rel_path = f"documenti/{safe_filename(client.get('ragione_sociale','cliente'))}/{safe_filename(categoria)}/{stamp}_{filename}"

    meta = storage_resource().write_bytes(rel_path, file_bytes, uploaded_file.type)
    doc = {
        "id": new_id("doc"),
        "created_at": now_iso(),
        "client_id": client_id,
        "cliente": client.get("ragione_sociale", ""),
        "categoria": categoria,
        "titolo": titolo or uploaded_file.name,
        "file_name": uploaded_file.name,
        "storage_path": rel_path,
        "storage_provider": meta.get("provider", ""),
        "url": meta.get("url", ""),
        "descrizione": descrizione,
        "size_bytes": len(file_bytes),
    }
    st.session_state.data["documents"].insert(0, doc)
    save_state()


def sidebar() -> str:
    st.sidebar.markdown("## FinancePlus 360")
    st.sidebar.caption(f"{APP_VERSION}")
    page = st.sidebar.radio(
        "Menu",
        [
            "Dashboard",
            "Clienti 360",
            "Documenti",
            "Richieste",
            "Scoring / Rating",
            "Centrale Rischi",
            "Report PDF",
            "Archivio / Impostazioni",
        ],
    )
    st.sidebar.markdown("---")
    try:
        provider = storage_resource().provider_name
    except Exception:
        provider = "non configurato"
    st.sidebar.info(f"Archivio: **{provider}**")
    return page


def page_dashboard() -> None:
    st.title("Dashboard FinancePlus 360")
    data = st.session_state.data
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Clienti", len(data["clients"]))
    c2.metric("Documenti", len(data["documents"]))
    c3.metric("Richieste", len(data["requests"]))
    c4.metric("Report", len(data["reports"]))

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Clienti recenti")
        df = pd.DataFrame(data["clients"])
        if df.empty:
            st.info("Nessun cliente inserito.")
        else:
            cols = [c for c in ["ragione_sociale", "partita_iva", "settore", "stato", "updated_at"] if c in df.columns]
            st.dataframe(df[cols].head(12), use_container_width=True, hide_index=True)

    with right:
        st.subheader("Richieste per stato")
        df = pd.DataFrame(data["requests"])
        if not df.empty and "stato" in df.columns:
            chart_df = df.groupby("stato").size().reset_index(name="numero")
            fig = px.bar(chart_df, x="stato", y="numero", text="numero")
            fig.update_layout(height=330, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nessuna richiesta da rappresentare.")

    st.subheader("Obiettivo del file unico")
    st.markdown(
        """
        Questa web app sostituisce il file Python desktop con una struttura **GitHub + Streamlit**:
        archivio su **Google Drive**, **pCloud** o locale, interfaccia browser, PDF automatici,
        fascicolo cliente e dati esportabili.
        """
    )


def page_clienti() -> None:
    st.title("Clienti 360")

    with st.expander("➕ Nuovo cliente", expanded=True):
        with st.form("client_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            ragione = c1.text_input("Ragione sociale *")
            piva = c2.text_input("Partita IVA")
            cf = c3.text_input("Codice fiscale")

            c4, c5, c6 = st.columns(3)
            settore = c4.text_input("ATECO / settore")
            email = c5.text_input("Email")
            pec = c6.text_input("PEC")

            c7, c8, c9 = st.columns(3)
            telefono = c7.text_input("Telefono")
            banca = c8.text_input("Banca principale")
            stato = c9.selectbox("Stato pratica", ["Nuovo", "In analisi", "Pronto banca", "Inviato", "Concluso"])

            note = st.text_area("Note")
            submitted = st.form_submit_button("Salva cliente", type="primary")
            if submitted:
                if not ragione.strip():
                    st.error("La ragione sociale è obbligatoria.")
                else:
                    item = {
                        "id": new_id("cli"),
                        "created_at": now_iso(),
                        "updated_at": now_iso(),
                        "ragione_sociale": ragione.strip(),
                        "partita_iva": piva.strip(),
                        "codice_fiscale": cf.strip(),
                        "settore": settore.strip(),
                        "email": email.strip(),
                        "pec": pec.strip(),
                        "telefono": telefono.strip(),
                        "banca": banca.strip(),
                        "stato": stato,
                        "note": note.strip(),
                    }
                    st.session_state.data["clients"].insert(0, item)
                    save_state()
                    st.success("Cliente salvato.")

    st.subheader("Elenco clienti")
    df = pd.DataFrame(st.session_state.data["clients"])
    if df.empty:
        st.info("Nessun cliente presente.")
        return

    q = st.text_input("Cerca cliente")
    if q:
        mask = df.apply(lambda row: q.lower() in " ".join(map(str, row.values)).lower(), axis=1)
        df = df[mask]

    cols = [c for c in ["ragione_sociale", "partita_iva", "codice_fiscale", "settore", "email", "pec", "banca", "stato"] if c in df.columns]
    st.dataframe(df[cols], use_container_width=True, hide_index=True)


def page_documenti() -> None:
    st.title("Archivio documentale")
    if not require_client():
        return

    opts = client_options()
    with st.form("doc_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        client_id = c1.selectbox("Cliente", list(opts.keys()), format_func=lambda x: opts[x])
        categoria = c2.selectbox("Categoria", ["Bilancio", "Centrale Rischi", "Visura", "Estratti conto", "Contratto", "Report", "Altro"])
        titolo = st.text_input("Titolo documento")
        uploaded = st.file_uploader("Carica file", type=None)
        descrizione = st.text_area("Descrizione")
        submitted = st.form_submit_button("Archivia documento", type="primary")

    if submitted:
        if uploaded is None:
            st.error("Carica un file.")
        else:
            try:
                save_uploaded_document(client_id, categoria, titolo, uploaded, descrizione)
                st.success("Documento archiviato.")
            except Exception as exc:
                st.error(f"Errore archiviazione documento: {exc}")

    st.subheader("Documenti archiviati")
    df = pd.DataFrame(st.session_state.data["documents"])
    if df.empty:
        st.info("Nessun documento archiviato.")
        return

    cols = [c for c in ["created_at", "cliente", "categoria", "titolo", "file_name", "url", "descrizione"] if c in df.columns]
    st.dataframe(df[cols], use_container_width=True, hide_index=True)


def page_richieste() -> None:
    st.title("Richieste finanziamento")
    if not require_client():
        return

    opts = client_options()
    with st.form("req_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        client_id = c1.selectbox("Cliente", list(opts.keys()), format_func=lambda x: opts[x])
        tipo = c2.text_input("Tipo richiesta", placeholder="Chirografario MCC, leasing, factoring...")
        importo = c3.text_input("Importo richiesto")

        c4, c5, c6 = st.columns(3)
        banca = c4.text_input("Banca / intermediario")
        priorita = c5.selectbox("Priorità", ["Bassa", "Media", "Alta", "Urgente"], index=1)
        stato = c6.selectbox("Stato", ["Bozza", "Da integrare", "In lavorazione", "Pronta banca", "Inviata", "Conclusa"])

        scadenza = st.date_input("Scadenza", value=None)
        descrizione = st.text_area("Descrizione")
        submitted = st.form_submit_button("Salva richiesta", type="primary")

    if submitted:
        client = get_client(client_id)
        item = {
            "id": new_id("req"),
            "created_at": now_iso(),
            "client_id": client_id,
            "cliente": client.get("ragione_sociale", "") if client else "",
            "tipo": tipo,
            "importo": parse_float(importo),
            "banca": banca,
            "priorita": priorita,
            "stato": stato,
            "scadenza": str(scadenza) if scadenza else "",
            "descrizione": descrizione,
        }
        st.session_state.data["requests"].insert(0, item)
        save_state()
        st.success("Richiesta salvata.")

    df = pd.DataFrame(st.session_state.data["requests"])
    if df.empty:
        st.info("Nessuna richiesta.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)


def page_scoring() -> None:
    st.title("Scoring / Rating simulativo")
    if not require_client():
        return

    opts = client_options()
    with st.form("score_form"):
        client_id = st.selectbox("Cliente", list(opts.keys()), format_func=lambda x: opts[x])
        c1, c2, c3 = st.columns(3)
        fatturato = c1.text_input("Fatturato")
        ebitda = c2.text_input("EBITDA")
        utile = c3.text_input("Utile netto")

        c4, c5, c6 = st.columns(3)
        patrimonio = c4.text_input("Patrimonio netto")
        debiti = c5.text_input("Debiti finanziari")
        utilizzo_cr = c6.text_input("Utilizzo CR %")

        c7, c8 = st.columns(2)
        scaduti_sconfini = c7.text_input("Scaduti / sconfini")
        importo = c8.text_input("Importo richiesto")

        submitted = st.form_submit_button("Calcola e salva scoring", type="primary")

    if submitted:
        client = get_client(client_id)
        payload = {
            "fatturato": fatturato,
            "ebitda": ebitda,
            "utile": utile,
            "patrimonio_netto": patrimonio,
            "debiti_finanziari": debiti,
            "utilizzo_cr_pct": utilizzo_cr,
            "scaduti_sconfini": scaduti_sconfini,
            "importo_richiesto": importo,
        }
        res = calculate_score(payload)
        item = {
            "id": new_id("score"),
            "created_at": now_iso(),
            "client_id": client_id,
            "cliente": client.get("ragione_sociale", "") if client else "",
            **payload,
            **res.to_dict(),
        }
        st.session_state.data["scores"].insert(0, item)
        save_state()

    latest = st.session_state.data["scores"][0] if st.session_state.data["scores"] else None
    if latest:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Score", latest["score"])
        c2.metric("Rating", latest["rating"])
        c3.metric("Semaforo", latest["semaforo"])
        c4.metric("Fido suggerito", euro(latest["fido_suggerito"]))

        st.subheader("Punti di forza")
        st.write(latest.get("punti_forza", []))
        st.subheader("Criticità")
        st.write(latest.get("criticita", []))
        st.subheader("Suggerimenti")
        st.write(latest.get("suggerimenti", []))

    df = pd.DataFrame(st.session_state.data["scores"])
    if not df.empty:
        st.subheader("Storico scoring")
        cols = [c for c in ["created_at", "cliente", "score", "rating", "semaforo", "fido_suggerito", "giudizio"] if c in df.columns]
        st.dataframe(df[cols], use_container_width=True, hide_index=True)


def parse_cr_text(text: str) -> list[dict[str, Any]]:
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("mese"):
            continue
        parts = [p.strip() for p in line.replace(",", ";").split(";")]
        if len(parts) < 3:
            continue
        rows.append({
            "mese": parts[0],
            "accordato": parts[1],
            "utilizzato": parts[2],
            "scaduti": parts[3] if len(parts) > 3 else 0,
            "sofferenze": parts[4] if len(parts) > 4 else 0,
            "sconfini": parts[5] if len(parts) > 5 else 0,
        })
    return rows


def page_cr() -> None:
    st.title("Centrale Rischi")
    if not require_client():
        return

    opts = client_options()
    client_id = st.selectbox("Cliente", list(opts.keys()), format_func=lambda x: opts[x])
    st.caption("Formato righe: mese;accordato;utilizzato;scaduti;sofferenze;sconfini")
    text = st.text_area(
        "Incolla dati CR",
        height=220,
        placeholder="2026-01;100000;76000;0;0;0\n2026-02;100000;82000;0;0;1500",
    )

    uploaded_csv = st.file_uploader("Oppure carica CSV", type=["csv"])
    if st.button("Analizza e salva CR", type="primary"):
        if uploaded_csv is not None:
            df = pd.read_csv(uploaded_csv, sep=None, engine="python")
            rows = df.to_dict("records")
        else:
            rows = parse_cr_text(text)

        result = analyze_cr_rows(rows)
        client = get_client(client_id)
        item = {
            "id": new_id("cr"),
            "created_at": now_iso(),
            "client_id": client_id,
            "cliente": client.get("ragione_sociale", "") if client else "",
            **result,
        }
        st.session_state.data["cr_analyses"].insert(0, item)
        save_state()

    latest = st.session_state.data["cr_analyses"][0] if st.session_state.data["cr_analyses"] else None
    if latest:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Mesi", latest.get("mesi_analizzati", 0))
        c2.metric("Utilizzo medio", f"{latest.get('utilizzo_medio_pct', 0)}%")
        c3.metric("Score CR", latest.get("score_cr", 0))
        c4.metric("Esito", latest.get("esito", "-"))
        st.write("Criticità:", latest.get("criticita", []))
        if latest.get("rows"):
            st.dataframe(pd.DataFrame(latest["rows"]), use_container_width=True, hide_index=True)


def page_report() -> None:
    st.title("Report PDF")
    if not require_client():
        return

    opts = client_options()
    c1, c2 = st.columns(2)
    client_id = c1.selectbox("Cliente", list(opts.keys()), format_func=lambda x: opts[x])
    report_type = c2.selectbox("Tipo report", ["Dossier banca", "Fascicolo cliente", "Report documentale", "Report Centrale Rischi"])

    if st.button("Genera PDF e archivia", type="primary"):
        client = get_client(client_id)
        docs = [d for d in st.session_state.data["documents"] if d["client_id"] == client_id]
        reqs = [r for r in st.session_state.data["requests"] if r["client_id"] == client_id]
        scores = [s for s in st.session_state.data["scores"] if s["client_id"] == client_id]
        crs = [c for c in st.session_state.data["cr_analyses"] if c["client_id"] == client_id]

        pdf_bytes = build_client_report_pdf(client or {}, docs, reqs, scores, crs, report_type)
        filename = f"FinancePlus360_{safe_filename(client.get('ragione_sociale','cliente') if client else 'cliente')}_{safe_filename(report_type)}.pdf"
        rel_path = f"report/{filename}"
        meta = storage_resource().write_bytes(rel_path, pdf_bytes, "application/pdf")

        report = {
            "id": new_id("rep"),
            "created_at": now_iso(),
            "client_id": client_id,
            "cliente": client.get("ragione_sociale", "") if client else "",
            "tipo": report_type,
            "file_name": filename,
            "storage_path": rel_path,
            "url": meta.get("url", ""),
        }
        st.session_state.data["reports"].insert(0, report)
        save_state()

        st.download_button("Scarica subito PDF", pdf_bytes, file_name=filename, mime="application/pdf")
        if meta.get("url"):
            st.success("PDF archiviato.")
            st.write(meta.get("url"))

    df = pd.DataFrame(st.session_state.data["reports"])
    if not df.empty:
        st.subheader("Report generati")
        st.dataframe(df, use_container_width=True, hide_index=True)


def page_settings() -> None:
    st.title("Archivio / Impostazioni")

    try:
        provider = storage_resource().provider_name
        st.success(f"Provider archivio attivo: {provider}")
    except Exception as exc:
        st.error(f"Provider non configurato: {exc}")

    c1, c2, c3 = st.columns(3)
    with c1:
        payload = json.dumps(st.session_state.data, ensure_ascii=False, indent=2).encode("utf-8")
        st.download_button("Esporta JSON", payload, "financeplus360_export.json", "application/json")

    with c2:
        uploaded = st.file_uploader("Importa JSON", type=["json"])
        if uploaded and st.button("Importa archivio"):
            st.session_state.data = json.loads(uploaded.getvalue().decode("utf-8"))
            save_state()
            st.success("Archivio importato.")

    with c3:
        if st.button("Carica demo"):
            demo_client = {
                "id": new_id("cli"),
                "created_at": now_iso(),
                "updated_at": now_iso(),
                "ragione_sociale": "DEMO FINANCEPLUS S.R.L.",
                "partita_iva": "00000000000",
                "codice_fiscale": "00000000000",
                "settore": "Servizi alle imprese",
                "email": "demo@financeplus.tech",
                "pec": "demo@pec.it",
                "telefono": "",
                "banca": "Banco BPM",
                "stato": "In analisi",
                "note": "Cliente dimostrativo per test web app Streamlit.",
            }
            st.session_state.data["clients"].insert(0, demo_client)
            save_state()
            st.success("Demo caricata.")

    st.subheader("Configurazione consigliata")
    st.markdown(
        """
        **Google Drive**: consigliato per Streamlit Cloud perché usa una service account e una cartella Drive condivisa.  
        **pCloud**: utile se vuoi mantenere l'archivio fuori da Google; serve token API pCloud.  
        **Local**: utile solo per test o uso su PC/server personale.
        """
    )

    with st.expander("Mostra struttura dati JSON"):
        st.json(st.session_state.data)


page = sidebar()

try:
    if page == "Dashboard":
        page_dashboard()
    elif page == "Clienti 360":
        page_clienti()
    elif page == "Documenti":
        page_documenti()
    elif page == "Richieste":
        page_richieste()
    elif page == "Scoring / Rating":
        page_scoring()
    elif page == "Centrale Rischi":
        page_cr()
    elif page == "Report PDF":
        page_report()
    elif page == "Archivio / Impostazioni":
        page_settings()
except StorageError as exc:
    st.error(str(exc))
    st.info("Controlla .streamlit/secrets.toml o i Secrets di Streamlit Cloud.")
