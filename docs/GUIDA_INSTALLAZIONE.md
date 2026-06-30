# Guida installazione elementare — FinancePlus 360 Streamlit

## 1. Cosa ottieni

Questa versione trasforma FinancePlus 360 in una web app Streamlit:

- si apre da browser;
- si pubblica tramite GitHub;
- si può usare su Streamlit Cloud;
- salva archivio su Google Drive, pCloud o locale;
- genera report PDF;
- mantiene anagrafiche, documenti, richieste, scoring e CR.

---

## 2. Scelta archivio

### Opzione consigliata: Google Drive

Usala se vuoi una configurazione più semplice con Streamlit Cloud.

Serve:

- account Google;
- progetto Google Cloud;
- Drive API abilitata;
- Service Account;
- cartella Drive condivisa con la service account.

### Opzione alternativa: pCloud

Usala se vuoi tenere i file su pCloud.

Serve:

- token API pCloud;
- scelta data center:
  - EU: `https://eapi.pcloud.com`
  - US: `https://api.pcloud.com`

### Opzione locale

Serve solo per test o uso su computer/server personale.

---

## 3. Installazione locale

Apri terminale nella cartella del progetto.

```bash
python -m venv .venv
```

Su Windows:

```bash
.venv\Scripts\activate
```

Su Mac/Linux:

```bash
source .venv/bin/activate
```

Installa dipendenze:

```bash
pip install -r requirements.txt
```

Copia secrets:

```bash
copy .streamlit\secrets.example.toml .streamlit\secrets.toml
```

Su Mac/Linux:

```bash
cp .streamlit/secrets.example.toml .streamlit/secrets.toml
```

Avvia:

```bash
streamlit run app.py
```

---

## 4. Caricamento su GitHub

```bash
git init
git add .
git commit -m "Prima versione FinancePlus 360 Streamlit"
git branch -M main
git remote add origin https://github.com/TUO-UTENTE/FinancePlus360-Streamlit.git
git push -u origin main
```

Non caricare `.streamlit/secrets.toml`.

---

## 5. Deploy su Streamlit Cloud

1. Vai su Streamlit Cloud.
2. Clicca nuova app.
3. Seleziona repository GitHub.
4. Branch: `main`.
5. Main file: `app.py`.
6. Apri impostazioni/secrets.
7. Incolla i secrets.
8. Avvia deploy.

---

## 6. Uso della web app

### Dashboard

Visualizza:

- numero clienti;
- documenti;
- richieste;
- report;
- grafici per stato pratica.

### Clienti 360

Inserisci:

- ragione sociale;
- partita IVA;
- codice fiscale;
- settore;
- email;
- PEC;
- banca;
- note.

### Documenti

Archivia file per cliente e categoria:

- Bilancio;
- Centrale Rischi;
- Visura;
- Estratti conto;
- Contratti;
- Report;
- Altro.

### Richieste

Inserisci pratica finanziaria:

- tipo;
- importo;
- banca;
- priorità;
- stato;
- descrizione.

### Scoring / Rating

Compila dati economico-finanziari:

- fatturato;
- EBITDA;
- utile;
- patrimonio netto;
- debiti;
- utilizzo CR;
- scaduti/sconfini;
- importo richiesto.

La web app calcola:

- score;
- rating;
- semaforo;
- fido suggerito;
- punti di forza;
- criticità;
- suggerimenti.

### Centrale Rischi

Incolla righe:

```text
2026-01;100000;76000;0;0;0
2026-02;100000;82000;0;0;1500
```

Formato:

```text
mese;accordato;utilizzato;scaduti;sofferenze;sconfini
```

### Report PDF

Genera PDF banca-ready per cliente.

---

## 7. Struttura archivio cloud

La web app crea/salva:

```text
financeplus_data.json
documenti/
  Nome_Cliente/
    Bilancio/
    Centrale_Rischi/
    Visura/
    Estratti_conto/
report/
```

---

## 8. Miglioramento successivo consigliato

Per arrivare a livello gestionale completo:

1. autenticazione utenti;
2. database PostgreSQL;
3. OCR documenti;
4. estrazione automatica da visura e report;
5. collegamento Gmail;
6. workflow pratiche banca/confidi;
7. backup automatico;
8. log attività.
