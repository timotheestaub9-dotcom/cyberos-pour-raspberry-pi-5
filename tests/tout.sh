#!/bin/bash
# Tous les tests de Cyber Zero, en parallèle. Usage : tests/tout.sh [dossier des photos]
cd "$(dirname "$0")" && o=$(mktemp -d) && P=${PY:-python3}
for t in "zero_ir.py $IRTEST" "zero_hw.py" "zero_pages.py pages $1" "zero_pages.py jeux $1" "zero_pages.py hasard 1" "zero_pages.py hasard 2" "zero_pages.py hasard 3"; do
  timeout 100 $P $t > "$o/${t//[ \/]/_}" 2>&1 & done; wait
grep -hE "RATÉ|RÉSULTAT|Error|^\{|aller-retour" "$o"/*; rm -r "$o"
