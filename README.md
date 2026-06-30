# FinancePlus 360 — Streamlit + GitHub + Archivio Cloud

Web app FinancePlus 360 pronta per GitHub e Streamlit.

## Funzioni incluse

- Dashboard FinancePlus 360
- Clienti 360
- Archivio documentale
- Richieste finanziamento
- Scoring / rating simulativo
- Analisi Centrale Rischi
- Report PDF banca-ready
- Archivio su:
  - Google Drive
  - pCloud
  - locale

## Struttura repository

```text
FinancePlus_360_Streamlit_GitHub/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .streamlit/
│   ├── config.toml
│   └── secrets.example.toml
├── financeplus/
│   ├── __init__.py
│   ├── reports.py
│   ├── scoring.py
│   ├── storage.py
│   └── utils.py
└── docs/
    └── GUIDA_INSTALLAZIONE.md
```

## Avvio locale

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Mac/Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .streamlit/secrets.example.toml .streamlit/secrets.toml
streamlit run app.py
```

## Deploy GitHub + Streamlit Cloud

1. Crea un repository GitHub.
2. Carica tutti i file di questa cartella.
3. Vai su Streamlit Community Cloud.
4. Crea una nuova app collegando il repository GitHub.
5. Main file: `app.py`.
6. Inserisci i secrets nel pannello Secrets.
7. Deploy.

## Archivio Google Drive

Configurazione consigliata per Streamlit Cloud.

1. Crea progetto Google Cloud.
2. Abilita Google Drive API.
3. Crea una Service Account.
4. Scarica il JSON della service account.
5. Crea una cartella su Google Drive, per esempio `FinancePlus360_Archivio`.
6. Condividi la cartella con l'email della service account.
7. Copia l'ID cartella Drive.
8. Nei secrets imposta:

```toml
[storage]
provider = "google_drive"

[google_drive]
root_folder_id = "ID_CARTELLA_DRIVE"
service_account_json = """
{... JSON SERVICE ACCOUNT ...}
"""
```

## Archivio pCloud

1. Crea un'app/API token pCloud.
2. Scegli data center:
   - `https://api.pcloud.com` per US
   - `https://eapi.pcloud.com` per EU
3. Nei secrets imposta:

```toml
[storage]
provider = "pcloud"

[pcloud]
access_token = "TOKEN_PCLOUD"
root_folder_id = 0
api_base = "https://eapi.pcloud.com"
```

## Nota sicurezza

Non caricare mai `.streamlit/secrets.toml` su GitHub. Usa `secrets.example.toml` come modello.
