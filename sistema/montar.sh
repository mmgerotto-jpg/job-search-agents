#!/usr/bin/env bash
# Builds everything for one role in one go: formatted resume, ATS version, letter and PDFs.
# usage: [SUFFIX=<Company>] bash sistema/montar.sh "<role folder>" <resume_module> [letter_module]
#   e.g. bash sistema/montar.sh "applications/Acme - Senior Operations Manager" build_acme
# "ATS: no" in Entregaveis.md skips the ATS version. SUFFIX adds the company to the end of the file names,
# useful where the platform keeps every resume you upload (LinkedIn Easy Apply).
# Builds in a temporary folder and copies at the end: a failure halfway leaves the role folder untouched,
# and writing straight into a cloud-synced folder can fail.
set -euo pipefail
if [[ $# -lt 2 ]]; then sed -n '2,8p' "$0"; exit 2; fi
SIS="$(cd "$(dirname "$0")" && pwd)"
ROLE="$(cd "$1" && pwd)"; RESUME="$2"; LETTER="${3:-}"; SUFFIX="${SUFFIX:-}"
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
export JOBSEARCH_OUT="$OUT"

cd "$ROLE/_partes"
python3 "$RESUME.py"
if grep -qiE '^[[:space:]]*-?[[:space:]]*ats[[:space:]]*:[[:space:]]*no' "$ROLE/Entregaveis.md" 2>/dev/null; then
  echo "ATS version skipped (Entregaveis.md)"
else
  PYTHONPATH=. python3 "$SIS/geradores/build_ats.py" "$RESUME" Candidate_Resume_ATS
fi
if [[ -n "$LETTER" ]]; then python3 "$LETTER.py"; fi

if command -v soffice >/dev/null; then
  for f in "$OUT"/*.docx; do                      # one file per call; the ATS version goes out as .docx
    [[ "$f" == *_ATS* ]] || soffice --headless --convert-to pdf --outdir "$OUT" "$f" >/dev/null
  done
else
  echo "WARNING: soffice (LibreOffice) not found: no PDF was made. Export it by hand before running auditar.py."
fi

for f in "$OUT"/*.docx "$OUT"/*.pdf; do
  [[ -f "$f" ]] || continue
  b="$(basename "$f")"; dest="${b%.*}${SUFFIX:+_$SUFFIX}.${b##*.}"
  cp "$f" "$ROLE/$dest"
  pages=""
  if [[ "$dest" == *.pdf ]] && command -v pdfinfo >/dev/null; then pages=" ($(pdfinfo "$f" | awk '/^Pages/{print $2}') pages)"; fi
  echo "ready: $dest$pages"
done
