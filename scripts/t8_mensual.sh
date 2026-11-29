#!/usr/bin/env bash
# Ejecución mensual de T8 (la lanza el Programador de tareas de Windows vía WSL).
# Calcula la nota del mes en curso con los datos publicados hasta ese momento.
# Después exporta las notas para el mapa (web/public/data). Salida en data/logs/t8_indice.log.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/logs
{
    echo "=== $(date -Iseconds)"
    # T11 actualiza alquiler y compraventas (si falla, T8 calcula con lo que ya hay);
    # T8 calcula y guarda; T9 exporta los ficheros que leen el mapa y la API.
    ~/.venvs/value_map/bin/python scripts/t11_mercado.py --apply ||
        echo "AVISO: T11 ha fallado; T8 usa las series ya cargadas"
    ~/.venvs/value_map/bin/python scripts/t8_indice.py --apply &&
        ~/.venvs/value_map/bin/python scripts/t9_exportar.py
    echo "--- salida: $?"
} >> data/logs/t8_indice.log 2>&1
