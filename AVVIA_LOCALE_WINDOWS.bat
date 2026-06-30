@echo off
title FinancePlus 360 Streamlit
echo ============================================
echo FinancePlus 360 - Avvio locale Streamlit
echo ============================================

if not exist .venv (
    echo Creo ambiente virtuale...
    python -m venv .venv
)

call .venv\Scripts\activate

echo Installo/aggiorno dipendenze...
pip install -r requirements.txt

if not exist .streamlit\secrets.toml (
    echo Creo secrets.toml da esempio...
    copy .streamlit\secrets.example.toml .streamlit\secrets.toml
)

echo Avvio web app...
streamlit run app.py

pause
