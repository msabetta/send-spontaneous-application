#!/usr/bin/env python3
"""
Invia candidature spontanee via email da un CSV.

CSV (colonne): email, nome_agenzia   (accetta anche "azienda"; le altre colonne sono ignorate)
Variabili d'ambiente: SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD

Esempi:
  python invia_candidature.py --agenzie agenzie.csv --template template.txt \
      --cv cv.pdf --nome "Mario Rossi" --ruolo "Platform Engineer" --dry-run
  python invia_candidature.py ... --limite 5
"""
import argparse
import csv
import logging
import mimetypes
import os
import random
import re
import smtplib
import ssl
import sys
import time
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from string import Template

log = logging.getLogger("candidature")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
INVIATE = Path("inviate.txt")   # indirizzi già contattati (evita doppi invii)
ERRORI = Path("errori.txt")     # invii falliti, da ritentare a mano


def leggi_destinatari(path: Path):
    visti = set()
    with path.open(newline="", encoding="utf-8-sig") as f:
        for riga in csv.DictReader(f):
            email = (riga.get("email") or "").strip().lower()
            nome = (riga.get("nome_agenzia") or riga.get("azienda") or "").strip()
            if not EMAIL_RE.match(email):
                log.warning("Email non valida, saltata: %r", email)
                continue
            if email in visti:
                continue
            visti.add(email)
            yield {"email": email, "nome": nome}


def gia_inviate() -> set[str]:
    if not INVIATE.exists():
        return set()
    righe = INVIATE.read_text(encoding="utf-8").splitlines()
    return {r.strip().lower() for r in righe if r.strip()}


def registra(path: Path, riga: str):
    with path.open("a", encoding="utf-8") as f:
        f.write(riga + "\n")


def costruisci_messaggio(dest: dict, cfg: dict) -> EmailMessage:
    corpo = Template(cfg["template"]).safe_substitute(
        nome_agenzia=dest["nome"] or "Gentile responsabile",
        candidato=cfg["nome"],
        ruolo=cfg["ruolo"],
        esperienza=cfg["esperienza"],
        disponibilita=cfg["disponibilita"],
    )
    oggetto = Template(cfg["oggetto"]).safe_substitute(
        ruolo=cfg["ruolo"], candidato=cfg["nome"]
    )

    msg = EmailMessage()
    msg["From"] = formataddr((cfg["nome"], cfg["mittente"]))
    msg["To"] = dest["email"]
    msg["Subject"] = oggetto
    msg.set_content(corpo)

    mime, _ = mimetypes.guess_type(cfg["cv_nome"])
    maintype, subtype = (mime or "application/octet-stream").split("/", 1)
    msg.add_attachment(cfg["cv_bytes"], maintype=maintype, subtype=subtype,
                       filename=cfg["cv_nome"])
    return msg


def apri_smtp() -> smtplib.SMTP:
    try:
        host = os.environ["SMTP_HOST"]
        user = os.environ["SMTP_USER"]
        password = os.environ["SMTP_PASSWORD"]
    except KeyError as e:
        sys.exit(f"Variabile d'ambiente mancante: {e.args[0]}")
    port = int(os.environ.get("SMTP_PORT", "587"))
    ctx = ssl.create_default_context()

    if port == 465:
        server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.ehlo()
        server.starttls(context=ctx)
        server.ehlo()
    server.login(user, password)
    return server


def main():
    p = argparse.ArgumentParser(description="Invio candidature spontanee via email")
    p.add_argument("--agenzie", type=Path, required=True, help="CSV con colonne email,nome_agenzia")
    p.add_argument("--template", type=Path, required=True, help="File di testo del messaggio")
    p.add_argument("--cv", type=Path, required=True, help="CV (PDF consigliato)")
    p.add_argument("--nome", required=True, help="Nome e cognome del candidato")
    p.add_argument("--ruolo", required=True, help="Ruolo per cui ti candidi")
    p.add_argument("--oggetto", default="Candidatura spontanea - $ruolo", help="Oggetto email")
    p.add_argument("--mittente", default="", help="Indirizzo mittente se SMTP_USER non è impostato")
    p.add_argument("--pausa-min", type=float, default=60, help="Pausa minima tra invii (s)")
    p.add_argument("--pausa-max", type=float, default=120, help="Pausa massima tra invii (s)")
    p.add_argument("--limite", type=int, default=0, help="Max email in questa esecuzione (0 = nessun limite)")
    p.add_argument("--dry-run", action="store_true", help="Mostra un'anteprima senza inviare")
    p.add_argument("--esperienza", required=True, help="Esperienza in una riga, es. 'Platform Engineer su Cloudera CDP'")
    p.add_argument("--disponibilita", required=True, help="Zona o tipo di disponibilità, es. 'Campania e in trasferta'")
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    mittente = os.environ.get("SMTP_USER") or args.mittente
    if not args.dry_run and not mittente:
        p.error("Imposta SMTP_USER oppure passa --mittente")
    if not args.cv.is_file():
        p.error(f"CV non trovato: {args.cv}")

    cfg = {
        "template": args.template.read_text(encoding="utf-8"),
        "cv_bytes": args.cv.read_bytes(),
        "cv_nome": args.cv.name,
        "nome": args.nome,
        "ruolo": args.ruolo,
        "oggetto": args.oggetto,
        "mittente": mittente,
        "esperienza": args.esperienza,
        "disponibilita": args.disponibilita,
    }

    gia = gia_inviate()
    destinatari = [d for d in leggi_destinatari(args.agenzie) if d["email"] not in gia]
    if args.limite > 0:
        destinatari = destinatari[:args.limite]
    log.info("Da contattare: %d (già inviate in precedenza: %d)", len(destinatari), len(gia))

    if not destinatari:
        log.info("Nulla da inviare.")
        return

    if args.dry_run:
        msg = costruisci_messaggio(destinatari[0], cfg)
        print(f"To: {msg['To']}\nSubject: {msg['Subject']}\n\n{msg.get_body().get_content()}")
        log.info("Dry run: nessuna email inviata.")
        return

    server = apri_smtp()
    inviate = 0
    try:
        for i, dest in enumerate(destinatari, 1):
            msg = costruisci_messaggio(dest, cfg)
            try:
                try:
                    server.send_message(msg)
                except smtplib.SMTPServerDisconnected:
                    log.warning("Connessione persa, riconnessione...")
                    server = apri_smtp()
                    server.send_message(msg)

                registra(INVIATE, dest["email"])
                inviate += 1
                log.info("[%d/%d] Inviata a %s", i, len(destinatari), dest["email"])
            except smtplib.SMTPException as e:
                registra(ERRORI, f"{dest['email']} | {e}")
                log.error("Errore per %s: %s", dest["email"], e)

            if i < len(destinatari):
                time.sleep(random.uniform(args.pausa_min, args.pausa_max))
    finally:
        try:
            server.quit()
        except Exception:
            pass

    log.info("Completato. Inviate: %d / %d", inviate, len(destinatari))


if __name__ == "__main__":
    main()
