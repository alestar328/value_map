#!/usr/bin/env bash
# Ejecución mensual de T8 (la lanza el Programador de tareas de Windows vía WSL).
# Calcula la nota del mes en curso con los datos publicados hasta ese momento.
# Deja la salida en data/logs/t8_indice.log.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/logs
{
    echo "=== $(date -Iseconds)"
    ~/.venvs/value_map/bin/python scripts/t8_indice.py --apply
    echo "--- salida: $?"
} >> data/logs/t8_indice.log 2>&1
