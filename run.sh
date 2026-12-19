#!/usr/bin/env bash
# Avvia invia_candidature.py in modalità anteprima (DRY_RUN=true, default)
# oppure invio reale (DRY_RUN=false, o argomento "invio").
#
# Uso:
#   ./run.sh                          # anteprima
#   ./run.sh invio [--limite N]       # invio reale, chiede conferma
#   DRY_RUN=false ./run.sh --limite 5

set -euo pipefail

# ---------- Configurazione ----------
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$DIR/invia_candidature.py"
AGENZIE="$DIR/agenzie.csv"
TEMPLATE="$DIR/template.txt"
CV="$DIR/cv.pdf"
ENV_FILE="$DIR/smtp.env"
MITTENTE="${MITTENTE:-m.sabetta89@gmail.com}"
NOME="${NOME:-Mario Sabetta}"
RUOLO="${RUOLO:-Platform Engineer}"
ESPERIENZA="${ESPERIENZA:-gestione di piattaforme Cloudera CDP in ambienti enterprise}"
DISPONIBILITA="${DISPONIBILITA:-Italia, con disponibilità a trasferte}"

# ---------- Funzioni ----------
errore() { echo "ERRORE: $*" >&2; exit 1; }
info()   { echo "[$(date '+%H:%M:%S')] $*"; }

uso() {
    cat <<EOF
Uso: $0 [invio] [--limite N]

  (nessun argomento)   anteprima, nessuna email inviata (DRY_RUN=true)
  invio                invio reale, chiede conferma (forza DRY_RUN=false)
  --limite N           invia al massimo N email in questa esecuzione

Esempi:
  ./run.sh
  ./run.sh invio --limite 5
  DRY_RUN=false ./run.sh --limite 5
EOF
    exit 1
}

# ---------- Parsing argomenti ----------
LIMITE=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        invio)     DRY_RUN="false"; shift ;;
        --limite)
            [[ $# -lt 2 ]] && errore "--limite richiede un numero"
            LIMITE="$2"; shift 2 ;;
        -h|--help) uso ;;
        *) errore "argomento sconosciuto: $1" ;;
    esac
done

DRY_RUN="${DRY_RUN:-true}"
[[ -n "$LIMITE" && ! "$LIMITE" =~ ^[0-9]+$ ]] && errore "--limite deve essere un numero intero"

# ---------- Verifiche preliminari ----------
command -v python3 >/dev/null || errore "python3 non installato"
[[ -f "$SCRIPT" ]]   || errore "manca $SCRIPT"
[[ -f "$AGENZIE" ]]  || errore "manca $AGENZIE"
[[ -f "$TEMPLATE" ]] || errore "manca $TEMPLATE"
[[ -f "$CV" ]]       || errore "manca $CV"

if [[ "$DRY_RUN" == "false" ]]; then
    [[ -f "$ENV_FILE" ]] || errore "manca $ENV_FILE (copia smtp.env.example e compilalo)"
    while IFS= read -r riga || [[ -n "$riga" ]]; do
        riga="${riga%$'\r'}"
        [[ "$riga" =~ ^(SMTP_[A-Z_]+)=(.*)$ ]] || continue
        valore="${BASH_REMATCH[2]}"
        [[ "${BASH_REMATCH[1]}" == "SMTP_PASSWORD" ]] && valore="${valore// /}"
        export "${BASH_REMATCH[1]}=$valore"
    done < "$ENV_FILE"
    
    for var in SMTP_HOST SMTP_USER SMTP_PASSWORD; do
        [[ -n "${!var:-}" ]] || errore "variabile $var vuota in $ENV_FILE"
    done
fi

# ---------- Comando ----------
ARGS=(
    --agenzie "$AGENZIE"
    --template "$TEMPLATE"
    --cv "$CV"
    --nome "$NOME"
    --ruolo "$RUOLO"
    --esperienza "$ESPERIENZA"
    --disponibilita "$DISPONIBILITA"
    --mittente "$MITTENTE"
)
[[ -n "$LIMITE" ]] && ARGS+=(--limite "$LIMITE")

if [[ "$DRY_RUN" == "true" ]]; then
    info "Modalità DRY-RUN: nessuna email verrà inviata."
    ARGS+=(--dry-run)
else
    info "Modalità INVIO REALE."
    read -r -p "Confermi l'invio? Scrivi 'si' per procedere: " risposta
    [[ "$risposta" == "si" ]] || { info "Annullato."; exit 0; }
fi

python3 "$SCRIPT" "${ARGS[@]}"
info "Fine. Log: inviate.txt | errori: errori.txt"
