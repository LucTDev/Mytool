#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MyTool - piccolo programma da terminale, personalizzabile senza programmare.

    mytool --version                 mostra la versione
    mytool aiuto                     elenco dei comandi
    mytool config                    apre il file di configurazione
    mytool aggiungi ciao Ciao!       crea un comando al volo
    mytool rinomina nuovonome        cambia il nome con cui richiami il programma
    mytool plugin                    funzioni scritte in Python (per i piu' curiosi)
"""
import difflib
import getpass
import importlib.util
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path

# Moduli "di serie" inclusi nell'eseguibile, cosi' i plugin possono usarli
# anche quando il programma e' installato (senza Python).
import base64, calendar, csv, fnmatch, glob, hashlib, json, math, random  # noqa: E401,F401
import secrets, socket, ssl, statistics, string, tempfile, textwrap, time  # noqa: E401,F401
import urllib.request, uuid, zipfile  # noqa: E401,F401

# Il nome del comando e' il nome del file eseguibile: se lo rinomini
# (con "rinomina" o a mano) cambia anche il nome da usare nel terminale.
if getattr(sys, "frozen", False):
    NOME_COMANDO = Path(sys.executable).stem
else:
    NOME_COMANDO = "mytool"

CONFIG_DEFAULT = """\
# =====================================================
#   FILE DI CONFIGURAZIONE  -  si modifica con il Blocco note
# =====================================================
# Le righe che iniziano con # sono commenti: vengono ignorate.
# Dopo aver modificato, salva il file. Non serve altro!

nome = Mio Tool
versione = 1.0.0
autore = Il tuo nome
descrizione = Il mio primo programma da terminale
saluto = Ciao {utente}! Scrivi "aiuto" per vedere cosa so fare.

# -----------------------------------------------------
# I TUOI COMANDI          formato:   parola = cosa deve fare
#
# 1) Rispondere con un testo:
#       ciao = Ciao {utente}!
# 2) Aprire un sito, un file o una cartella:
#       sito = apri: https://example.com
# 3) Cercare quello che scrivi dopo il comando (si apre il browser):
#       search = cerca: https://www.google.com/search?q={q}
#    Poi scrivi:  mytool search gatti simpatici
# 4) Eseguire un comando del computer:
#       lista = esegui: dir        (Windows)
#       lista = esegui: ls         (Linux)
#
# Parole magiche utilizzabili ovunque:
#   {utente} nome utente del computer     {ora} ora attuale
#   {data}   data di oggi                 {sistema} Windows o Linux
#   {args}   quello che scrivi dopo il comando
#   {q}      come {args}, ma pronto per essere messo in un indirizzo web
#   \\n       va a capo
# -----------------------------------------------------
[comandi]
ciao = Ciao {utente}, che bello vederti!
orario = Sono le {ora} del {data}
eco = Hai scritto: {args}
sito = apri: https://example.com
search = cerca: https://www.google.com/search?q={q}
yt = cerca: https://www.youtube.com/results?search_query={q}
"""

ESEMPI_PLUGIN = {
    "dado.py": '''\
# PLUGIN DI ESEMPIO
# Il nome del file (dado) e' il nome del comando:  mytool dado   /   mytool dado 20
# Qui sotto puoi scrivere qualsiasi codice Python. La funzione "esegui" riceve
# la lista delle parole scritte dopo il comando e restituisce il testo da mostrare.
import random

DESCRIZIONE = "Tira un dado (facoltativo: quante facce, es. dado 20)"


def esegui(argomenti):
    facce = 6
    if argomenti and argomenti[0].isdigit():
        facce = max(2, int(argomenti[0]))
    return f"Dado a {facce} facce: {random.randint(1, facce)}"
''',
    "trovafile.py": '''\
# PLUGIN DI ESEMPIO: una vera ricerca.
# Uso:  mytool trovafile fattura
# Cerca file e cartelle il cui nome contiene la parola, partendo dalla cartella corrente.
import os

DESCRIZIONE = "Cerca file per nome nella cartella corrente e sottocartelle"


def esegui(argomenti):
    if not argomenti:
        return "Scrivi cosa cercare, ad esempio:  trovafile fattura"
    parola = " ".join(argomenti).lower()
    trovati = 0
    for cartella, sottocartelle, files in os.walk("."):
        sottocartelle[:] = [d for d in sottocartelle if not d.startswith(".")]
        for nome in files + sottocartelle:
            if parola in nome.lower():
                print(os.path.join(cartella, nome))
                trovati += 1
                if trovati >= 50:
                    return "... mi fermo ai primi 50 risultati"
    return f"Trovati: {trovati}"
''',
}

# Comandi "di fabbrica": non si possono ridefinire.
RISERVATI = {
    "version", "versione", "--version", "-v",
    "help", "aiuto", "--help", "-h", "-?", "/?",
    "comandi", "lista", "info", "config", "percorso",
    "aggiungi", "rimuovi", "rinomina", "plugin", "reset", "shell", "esci", "exit",
}


# ---------------------------------------------------------------- file config
def cartella_config():
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / NOME_COMANDO


def file_config():
    return cartella_config() / "config.txt"


def cartella_plugin():
    return cartella_config() / "plugin"


def crea_esempi_plugin():
    """Crea la cartella plugin con due esempi (solo se la cartella non esiste)."""
    cartella = cartella_plugin()
    if cartella.exists():
        return
    try:
        cartella.mkdir(parents=True, exist_ok=True)
        for nome, codice in ESEMPI_PLUGIN.items():
            (cartella / nome).write_text(codice, encoding="utf-8")
    except OSError:
        pass


def crea_config_default(percorso):
    try:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(CONFIG_DEFAULT, encoding="utf-8")
    except OSError as e:
        print(f"Non riesco a creare il file di configurazione: {e}")
        return
    crea_esempi_plugin()


def leggi_righe(percorso):
    try:
        return percorso.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return CONFIG_DEFAULT.splitlines()


def carica_config():
    cfg = {"nome": "Mio Tool", "versione": "1.0.0", "autore": "",
           "descrizione": "", "saluto": ""}
    comandi = {}
    percorso = file_config()
    if not percorso.exists():
        crea_config_default(percorso)
    sezione = "generale"
    for riga in leggi_righe(percorso):
        r = riga.strip()
        if not r or r.startswith(("#", ";")):
            continue
        if r.startswith("[") and r.endswith("]"):
            sezione = r[1:-1].strip().lower()
            continue
        if "=" not in r:
            continue
        chiave, valore = r.split("=", 1)
        chiave, valore = chiave.strip().lower(), valore.strip()
        if not chiave:
            continue
        if sezione.startswith("comand"):
            comandi[chiave] = valore
        else:
            cfg[chiave] = valore
    return cfg, comandi


def salva_comando(nome, risposta):
    """Aggiunge (o sostituisce) un comando nella sezione [comandi]."""
    percorso = file_config()
    if not percorso.exists():
        crea_config_default(percorso)
    righe = leggi_righe(percorso)
    nuova = f"{nome} = {risposta}"
    inizio = fine = None
    for i, r in enumerate(righe):
        s = r.strip().lower()
        if s.startswith("[") and s.endswith("]"):
            if inizio is not None and fine is None:
                fine = i
            if s[1:-1].strip().startswith("comand"):
                inizio = i
    if inizio is None:
        righe += ["", "[comandi]", nuova]
    else:
        if fine is None:
            fine = len(righe)
        trovato = False
        for i in range(inizio + 1, fine):
            r = righe[i].strip()
            if r and not r.startswith(("#", ";")) and "=" in r \
                    and r.split("=", 1)[0].strip().lower() == nome:
                righe[i] = nuova
                trovato = True
                break
        if not trovato:
            pos = fine
            while pos > inizio + 1 and not righe[pos - 1].strip():
                pos -= 1
            righe.insert(pos, nuova)
    percorso.write_text("\n".join(righe) + "\n", encoding="utf-8")


def togli_comando(nome):
    percorso = file_config()
    righe = leggi_righe(percorso)
    nuove, tolto, in_comandi = [], False, False
    for r in righe:
        s = r.strip()
        if s.startswith("[") and s.endswith("]"):
            in_comandi = s[1:-1].strip().lower().startswith("comand")
        elif in_comandi and s and not s.startswith(("#", ";")) and "=" in s \
                and s.split("=", 1)[0].strip().lower() == nome:
            tolto = True
            continue
        nuove.append(r)
    if tolto:
        percorso.write_text("\n".join(nuove) + "\n", encoding="utf-8")
    return tolto


# ------------------------------------------------------------------ utilita'
def riempi(testo, argomenti=""):
    adesso = datetime.now()
    try:
        utente = getpass.getuser()
    except Exception:
        utente = "amico"
    sost = {
        "utente": utente,
        "ora": adesso.strftime("%H:%M"),
        "data": adesso.strftime("%d/%m/%Y"),
        "sistema": platform.system(),
        "cartella": os.getcwd(),
        "args": argomenti,
        "q": urllib.parse.quote_plus(argomenti),
    }
    # una sola passata: quello che scrivi tu non viene "rielaborato"
    testo = re.sub(r"\{(\w+)\}", lambda m: sost.get(m.group(1), m.group(0)), testo)
    return testo.replace("\\n", "\n")


def apri_predefinito(destinazione):
    """Apre un sito, un file o una cartella con il programma predefinito."""
    destinazione = str(destinazione)
    try:
        if destinazione.lower().startswith(("http://", "https://")):
            if not webbrowser.open(destinazione):
                print(f"Non trovo un browser. Apri questo indirizzo:\n  {destinazione}")
        elif os.name == "nt":
            os.startfile(destinazione)  # noqa
        elif sys.platform == "darwin":
            subprocess.run(["open", destinazione], check=False)
        elif shutil.which("xdg-open"):
            subprocess.run(["xdg-open", destinazione], check=False)
        else:
            raise OSError("xdg-open non trovato")
    except Exception:
        print(f"Non riesco ad aprirlo da solo. Percorso:\n  {destinazione}")


def apri_in_editor(percorso):
    """Apre un file di testo nell'editor (Blocco note, gedit, nano...)."""
    if os.name == "nt" or sys.platform == "darwin" or shutil.which("xdg-open"):
        apri_predefinito(percorso)
        return
    for editor in (os.environ.get("EDITOR"), "nano", "vi"):
        if editor and shutil.which(editor):
            subprocess.run([editor, str(percorso)], check=False)
            return
    print(f"Apri a mano questo file con un editor di testo:\n  {percorso}")


# ------------------------------------------------------------------- plugin
def trova_plugin():
    cartella = cartella_plugin()
    if not cartella.is_dir():
        return {}
    trovati = {}
    for p in sorted(cartella.glob("*.py")):
        nome = p.stem.lower()
        if nome.startswith("_") or nome in RISERVATI:
            continue
        trovati[nome] = p
    return trovati


def carica_plugin(percorso):
    spec = importlib.util.spec_from_file_location(f"plugin_{percorso.stem}", percorso)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def esegui_plugin(nome, percorso, argomenti):
    try:
        modulo = carica_plugin(percorso)
        funzione = getattr(modulo, "esegui", None)
        if funzione is None:
            print(f"Il plugin '{nome}' non contiene la funzione 'esegui'.")
            return 1
        risultato = funzione(list(argomenti))
        if risultato is not None:
            print(risultato)
        return 0
    except Exception as e:
        print(f"Errore nel plugin '{nome}': {type(e).__name__}: {e}")
        return 1


# ------------------------------------------------------------ comandi base
def cmd_versione(cfg, resto, comandi):
    print(f"{cfg['nome']} {cfg['versione']}")
    return 0


def cmd_aiuto(cfg, resto, comandi):
    n = NOME_COMANDO
    print(f"{cfg['nome']} {cfg['versione']}")
    if cfg["descrizione"]:
        print(cfg["descrizione"])
    print(f"""
Uso:  {n} <comando>

Comandi base:
  --version            mostra la versione
  aiuto                mostra questo aiuto
  info                 informazioni sul programma
  comandi              elenca i tuoi comandi personalizzati
  config               apre il file di configurazione (modifica qui!)
  percorso             mostra dove si trova il file di configurazione
  aggiungi <nome> <cosa fa>   crea un tuo comando al volo
  rimuovi <nome>       cancella un tuo comando
  rinomina <nuovonome> cambia il nome con cui richiami il programma
  plugin               funzioni scritte in Python (esempi inclusi)
  reset                ripristina la configurazione di fabbrica
  shell                modalita' interattiva (scrivi 'esci' per uscire)""")
    if comandi:
        print("\nI tuoi comandi:")
        for nome in sorted(comandi):
            print(f"  {nome}")
    plugin = trova_plugin()
    if plugin:
        print("\nI tuoi plugin:")
        for nome in plugin:
            print(f"  {nome}")
    return 0


def cmd_info(cfg, resto, comandi):
    print(f"Nome:        {cfg['nome']}")
    print(f"Versione:    {cfg['versione']}")
    if cfg["autore"]:
        print(f"Autore:      {cfg['autore']}")
    if cfg["descrizione"]:
        print(f"Descrizione: {cfg['descrizione']}")
    print(f"Comando:     {NOME_COMANDO}")
    print(f"Sistema:     {platform.system()} {platform.release()}")
    print(f"Python:      {platform.python_version()}")
    print(f"Config:      {file_config()}")
    print(f"Plugin:      {cartella_plugin()}")
    return 0


def cmd_comandi(cfg, resto, comandi):
    if not comandi:
        print(f"Non hai ancora comandi. Prova:  {NOME_COMANDO} aggiungi ciao Ciao a tutti!")
        return 0
    print("I tuoi comandi:")
    for nome in sorted(comandi):
        print(f"  {nome:<15} -> {comandi[nome]}")
    return 0


def cmd_config(cfg, resto, comandi):
    percorso = file_config()
    if not percorso.exists():
        crea_config_default(percorso)
    print(f"Apro: {percorso}")
    apri_in_editor(percorso)
    return 0


def cmd_percorso(cfg, resto, comandi):
    print(file_config())
    return 0


def cmd_aggiungi(cfg, resto, comandi):
    if len(resto) < 2:
        print(f'Uso:  {NOME_COMANDO} aggiungi <nome> <cosa fa>')
        print(f'Esempi:')
        print(f'  {NOME_COMANDO} aggiungi saluto Buongiorno {{utente}}!')
        print(f'  {NOME_COMANDO} aggiungi search "cerca: https://www.google.com/search?q={{q}}"')
        return 1
    nome = resto[0].lower()
    if nome in RISERVATI or nome.startswith("-"):
        print(f"'{nome}' e' un comando di base, scegli un altro nome.")
        return 1
    if "=" in nome or " " in nome:
        print("Il nome del comando deve essere una sola parola, senza '='.")
        return 1
    try:
        salva_comando(nome, " ".join(resto[1:]))
    except OSError as e:
        print(f"Non riesco a salvare: {e}")
        return 1
    print(f"Fatto! Ora puoi usare:  {NOME_COMANDO} {nome}")
    return 0


def cmd_rimuovi(cfg, resto, comandi):
    if not resto:
        print(f"Uso:  {NOME_COMANDO} rimuovi <nome>")
        return 1
    if togli_comando(resto[0].lower()):
        print(f"Comando '{resto[0]}' rimosso.")
        return 0
    print(f"Il comando '{resto[0]}' non esiste.")
    return 1


def cmd_rinomina(cfg, resto, comandi):
    if not resto:
        print(f"Uso:  {NOME_COMANDO} rinomina <nuovonome>")
        print(f"Esempio:  {NOME_COMANDO} rinomina ciao   (poi lo richiami con: ciao --version)")
        return 1
    nuovo = resto[0].strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", nuovo):
        print("Il nome puo' contenere solo lettere, numeri, - e _ (niente spazi o punti).")
        return 1
    if not getattr(sys, "frozen", False):
        print("Stai usando il file mytool.py, non il programma installato.")
        print("Rinominare funziona dall'eseguibile installato (.exe o file Linux).")
        print("In alternativa ricostruiscilo con il nuovo nome:  build_xxx <nuovonome>")
        return 1
    attuale = Path(sys.executable).resolve()
    if nuovo.lower() == attuale.stem.lower():
        print("Si chiama gia' cosi'.")
        return 1
    trovato = shutil.which(nuovo)
    if trovato and Path(trovato).resolve() != attuale:
        print(f"Sul computer esiste gia' un programma chiamato '{nuovo}': scegli un altro nome.")
        return 1
    destinazione = attuale.with_name(nuovo + attuale.suffix)
    if destinazione.exists():
        print(f"Esiste gia' un file '{destinazione.name}' in quella cartella.")
        return 1
    try:
        attuale.rename(destinazione)
    except PermissionError:
        print("Non ho il permesso di rinominare il programma in questa cartella.")
        if os.name != "nt":
            print(f"Riprova con:  sudo {attuale} rinomina {nuovo}")
        return 1
    except OSError as e:
        print(f"Non riesco a rinominare: {e}")
        return 1
    vecchia = cartella_config()
    nuova = vecchia.with_name(nuovo)
    if vecchia.exists():
        if nuova.exists():
            print(f"Nota: esiste gia' una configurazione per '{nuovo}', uso quella.")
        else:
            try:
                vecchia.rename(nuova)
            except OSError:
                print(f"Non sono riuscito a spostare la configurazione da {vecchia}")
    print(f"Fatto! Da ora scrivi:  {nuovo} --version")
    print(f"(il vecchio nome '{attuale.stem}' non funziona piu')")
    return 0


def cmd_plugin(cfg, resto, comandi):
    crea_esempi_plugin()
    cartella = cartella_plugin()
    if resto and resto[0].lower() in ("apri", "open"):
        cartella.mkdir(parents=True, exist_ok=True)
        print(f"Apro la cartella: {cartella}")
        apri_predefinito(cartella)
        return 0
    print(f"Cartella plugin: {cartella}")
    print("Un plugin e' un file .py: il nome del file e' il nome del comando.\n")
    plugin = trova_plugin()
    if not plugin:
        print("Non ci sono plugin. Copia qui un file .py (vedi LEGGIMI.txt).")
    for nome, percorso in plugin.items():
        try:
            descrizione = getattr(carica_plugin(percorso), "DESCRIZIONE", "")
        except Exception as e:
            descrizione = f"[ERRORE: {type(e).__name__}: {e}]"
        print(f"  {nome:<14} {descrizione}")
    print(f"\nPer aprire la cartella:  {NOME_COMANDO} plugin apri")
    return 0


def cmd_reset(cfg, resto, comandi):
    risposta = input("Questo cancella TUTTE le tue personalizzazioni. Continuare? (s/N) ")
    if risposta.strip().lower() in ("s", "si", "y", "yes"):
        crea_config_default(file_config())
        print("Configurazione ripristinata.")
    else:
        print("Annullato.")
    return 0


def cmd_shell(cfg, resto, comandi):
    print(f"{cfg['nome']} {cfg['versione']} - modalita' interattiva. Scrivi 'esci' per uscire.")
    while True:
        try:
            riga = input(f"{NOME_COMANDO}> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not riga:
            continue
        if riga.lower() in ("esci", "exit", "quit"):
            return 0
        try:
            argv = shlex.split(riga)
        except ValueError:
            argv = riga.split()
        principale(argv)


BASE = {
    "version": cmd_versione, "versione": cmd_versione,
    "--version": cmd_versione, "-v": cmd_versione,
    "help": cmd_aiuto, "aiuto": cmd_aiuto, "--help": cmd_aiuto,
    "-h": cmd_aiuto, "-?": cmd_aiuto, "/?": cmd_aiuto,
    "info": cmd_info, "comandi": cmd_comandi, "lista": cmd_comandi,
    "config": cmd_config, "percorso": cmd_percorso,
    "aggiungi": cmd_aggiungi, "rimuovi": cmd_rimuovi, "rinomina": cmd_rinomina,
    "plugin": cmd_plugin, "reset": cmd_reset, "shell": cmd_shell,
}


# ---------------------------------------------------------------- principale
def esegui_comando_utente(cmd, valore, resto):
    args = " ".join(resto)
    prefisso, _, corpo = valore.partition(":")
    prefisso = prefisso.strip().lower()
    if prefisso == "esegui":
        subprocess.run(riempi(corpo.strip(), args), shell=True)
    elif prefisso in ("apri", "cerca"):
        modello = corpo.strip()
        if "{q}" in modello and not args:
            print(f"Scrivi cosa cercare, ad esempio:  {NOME_COMANDO} {cmd} gatti simpatici")
            return 1
        apri_predefinito(riempi(modello, args))
    else:
        print(riempi(valore, args))
    return 0


def principale(argv):
    cfg, comandi = carica_config()

    if not argv:
        print(riempi(cfg["saluto"]) if cfg["saluto"] else f"{cfg['nome']} {cfg['versione']}")
        print(f"Scrivi '{NOME_COMANDO} aiuto' per l'elenco dei comandi.")
        return 0

    cmd, resto = argv[0], argv[1:]
    chiave = cmd if cmd in BASE else cmd.lower()

    if chiave in BASE:
        return BASE[chiave](cfg, resto, comandi)
    if chiave in comandi:
        return esegui_comando_utente(chiave, comandi[chiave], resto)
    plugin = trova_plugin()
    if chiave in plugin:
        return esegui_plugin(chiave, plugin[chiave], resto)

    print(f"Comando '{cmd}' non riconosciuto.")
    simili = difflib.get_close_matches(chiave, list(comandi) + list(plugin) + list(BASE), n=1)
    if simili:
        print(f"Forse intendevi: {simili[0]}")
    print(f"Scrivi '{NOME_COMANDO} aiuto' per l'elenco dei comandi.")
    return 1


def main():
    for flusso in (sys.stdout, sys.stderr):
        try:
            flusso.reconfigure(errors="replace")
        except Exception:
            pass
    try:
        sys.exit(principale(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
