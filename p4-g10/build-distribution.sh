#!/bin/bash
# Script para generar la distribución

set -e  # Exit on error

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║ Generador de Distribución - Buscador del Quijote            ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

TEAM_NUMBER="${1:-10}"  # Por defecto equipo 10

echo "1. Verificando Python..."
python3 --version

echo ""
echo "2. Instalando herramientas de build..."
python3 -m pip install --quiet build wheel setuptools

echo ""
echo "3. Construyendo wheel..."
cd "$(dirname "$0")"
python3 -m build --wheel --quiet

echo ""
echo "4. Wheel generado:"
ls -lh dist/*.whl | awk '{print "   " $NF " (" $5 ")"}'

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║ ✓ Distribución lista                                        ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Próximos pasos:"
echo ""
echo "1. GitHub Release:"
echo "   git tag p4v1.0"
echo "   git push origin p4v1.0"
echo ""
echo "2. Entregar wheel:"
echo "   dist/fdi_pln_26_${TEAM_NUMBER}_p4-1.0-py3-none-any.whl"
echo ""
