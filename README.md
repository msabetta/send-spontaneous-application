# Invio candidature spontanee

Script Python e bash per inviare candidature spontanee via email ad agenzie e aziende da un elenco CSV, con anteprima, limite di invii e registro degli invii già effettuati.

## Contenuto del progetto

| File | Descrizione |
|------|-------------|
| `invia_candidature.py` | Legge il CSV, personalizza il messaggio e invia le email |
| `run.sh` | Avvia lo script in modalità anteprima o invio reale |
| `agenzie.csv` | Destinatari, formato `email,nome_agenzia` |
| `template.txt` | Testo del messaggio con variabili `$candidato`, `$ruolo`, `$esperienza`, `$disponibilita`, `$nome_agenzia` |
| `smtp.env.example` | Modello per le credenziali SMTP |
| `smtp.env` | Credenziali reali (non versionato) |
| `cv.pdf` | Curriculum da allegare (non versionato) |
| `inviate.txt` | Indirizzi già contattati, creato automaticamente |
| `errori.txt` | Invii falliti, creato automaticamente |

## Requisiti

- Python 3.9 o superiore
- Un account Gmail con verifica in due passaggi attiva
- Una App Password generata su https://myaccount.google.com/apppasswords

## Configurazione

1. Copia il file di esempio e proteggilo:

   ```bash
   cp smtp.env.example smtp.env
   chmod 600 smtp.env
   ```

2. Inserisci in `smtp.env` il tuo indirizzo e la App Password, senza virgolette e senza spazi.

3. Metti il tuo CV in `cv.pdf` nella cartella del progetto.

## Uso

Anteprima del primo messaggio, senza inviare nulla (modalità predefinita):

```bash
./run.sh
```

Invio reale, con conferma e limite di 5 email:

```bash
./run.sh invio --limite 5
```

Le variabili `NOME`, `RUOLO`, `ESPERIENZA` e `DISPONIBILITA` si possono sovrascrivere al volo:

```bash
RUOLO="DevOps Engineer" ./run.sh
```

## Sicurezza

- Non versionare `smtp.env`, `cv.pdf` e `agenzie.csv`: sono esclusi dal `.gitignore`.
- Non scrivere la password nei comandi o nel terminale condiviso.
- Invia solo a indirizzi aziendali pubblici e ricorda il consenso al trattamento dei dati (GDPR).

## Note

- Il file `inviate.txt` evita doppi invii. Se modifichi il template e vuoi ricontattare tutti, cancellalo.
- Tra un invio e l'altro lo script attende un intervallo casuale (60–120 secondi, modificabile con `--pausa-min` e `--pausa-max`).
- Gmail limita il numero di email al giorno: distribuisci gli invii su più giorni se hai molti destinatari.