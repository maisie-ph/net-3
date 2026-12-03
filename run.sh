#!/bin/zsh
# Start the app with the Python that has duckdb, polars and pyvis installed:  ./run.sh
cd "$(dirname "$0")"
exec "$HOME/.pyenv/versions/3.12.3/bin/python" -m streamlit run app.py "$@"
