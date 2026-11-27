#!/usr/bin/env bash
# Ejecución diaria de T7 (la lanza el Programador de tareas de Windows vía WSL).
# Deja la salida en data/logs/t7_noticias.log.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/logs
{
    echo "=== $(date -Iseconds)"
    ~/.venvs/value_map/bin/python scripts/t7_noticias.py --apply
    echo "--- salida: $?"
} >> data/logs/t7_noticias.log 2>&1
