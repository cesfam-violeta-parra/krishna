#!/bin/sh
# Compila el informe y deja main.pdf en esta carpeta.
set -e
cd "$(dirname "$0")"
tectonic -X compile main.tex
