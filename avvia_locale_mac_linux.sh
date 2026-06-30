#!/usr/bin/env bash
set -e
echo "FinancePlus 360 - Avvio locale Streamlit"

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

source .venv/bin/activate
pip install -r requirements.txt

if [ ! -f ".streamlit/secrets.toml" ]; then
  cp .streamlit/secrets.example.toml .streamlit/secrets.toml
fi

streamlit run app.py
