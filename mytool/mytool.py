#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MyTool - piccolo programma da terminale, personalizzabile senza programmare.
MyTool - small terminal program, customizable without programming.

    mytool --version                 versione / version
    mytool aiuto | help              elenco comandi / list of commands
    mytool lingua inglese            cambia lingua / change language (it en es fr de pt)
    mytool config                    file di configurazione / settings file
    mytool aggiungi ciao Ciao!       nuovo comando / new command
    mytool rinomina nuovonome        nuovo nome / new name
    mytool plugin                    funzioni in Python / Python functions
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
import unicodedata
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path
from string import Template

# Moduli "di serie" inclusi nell'eseguibile, cosi' i plugin possono usarli
# anche quando il programma e' installato (senza Python).
import base64, calendar, csv, fnmatch, glob, hashlib, json, math, random  # noqa: E401,F401
import secrets, socket, ssl, statistics, string, tempfile, textwrap, time  # noqa: E401,F401
import urllib.request, uuid, zipfile  # noqa: E401,F401

sys.dont_write_bytecode = True  # i plugin non lasciano cartelle __pycache__

# Il nome del comando e' il nome del file eseguibile: se lo rinomini
# (con "rinomina" o a mano) cambia anche il nome da usare nel terminale.


def _appimage_corrente():
    """Percorso del file .AppImage in uso (None se non siamo dentro un AppImage)."""
    appimage, appdir = os.environ.get("APPIMAGE"), os.environ.get("APPDIR")
    if not (getattr(sys, "frozen", False) and appimage and appdir):
        return None
    try:
        # APPIMAGE puo' essere ereditata da un'altra app: vale solo se siamo davvero dentro APPDIR
        if Path(sys.executable).resolve().is_relative_to(Path(appdir).resolve()) \
                and Path(appimage).is_file():
            return Path(appimage)
    except (OSError, ValueError):
        pass
    return None


APPIMAGE = _appimage_corrente()
if APPIMAGE:
    # nome del file senza ".AppImage" e senza versione/architettura
    # (mytool-1.0.0-x86_64.AppImage -> mytool); un file rinominato resta com'e'.
    NOME_COMANDO = APPIMAGE.name
    if NOME_COMANDO.lower().endswith(".appimage"):
        NOME_COMANDO = re.sub(r"(-v?\d[\w.]*)?-(x86_64|aarch64|armhf|arm64|amd64|i386|i686)$",
                              "", NOME_COMANDO[:-9])
    NOME_COMANDO = NOME_COMANDO or "mytool"
elif getattr(sys, "frozen", False):
    NOME_COMANDO = Path(sys.executable).stem
else:
    NOME_COMANDO = "mytool"


# =====================================================================
#  LINGUE
# =====================================================================
LINGUE = ["it", "en", "es", "fr", "de", "pt"]
NOME_LINGUA = {"it": "Italiano", "en": "English", "es": "Español",
               "fr": "Français", "de": "Deutsch", "pt": "Português"}
LINGUA = "it"  # lingua attiva (letta dal file di configurazione)


def norm(s):
    """Minuscolo e senza accenti: cosi' 'añadir' = 'anadir', 'Öffnen' = 'oeffnen'."""
    s = s.strip().lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


_ALIAS_LINGUA_RAW = {
    "it": "italiano italian italien italienisch it",
    "en": "inglese english ingles anglais englisch en",
    "es": "spagnolo spanish espanol espagnol spanisch es",
    "fr": "francese french frances francais franzoesisch fr",
    "de": "tedesco german aleman allemand deutsch alemao de",
    "pt": "portoghese portuguese portugues portugais portugiesisch pt",
}
ALIAS_LINGUA = {norm(a): l for l, raw in _ALIAS_LINGUA_RAW.items() for a in raw.split()}

# nomi dei comandi di base (il primo e' quello mostrato nell'aiuto)
CMD = {
    "it": dict(version="--version", help="aiuto", commands="comandi", info="info", config="config",
               path="percorso", add="aggiungi", remove="rimuovi", rename="rinomina",
               plugin="plugin", language="lingua", reset="reset", shell="shell"),
    "en": dict(version="--version", help="help", commands="commands", info="info", config="config",
               path="path", add="add", remove="remove", rename="rename",
               plugin="plugin", language="language", reset="reset", shell="shell"),
    "es": dict(version="--version", help="ayuda", commands="comandos", info="info", config="config",
               path="ruta", add="anadir", remove="quitar", rename="renombrar",
               plugin="plugin", language="idioma", reset="restablecer", shell="shell"),
    "fr": dict(version="--version", help="aide", commands="commandes", info="info", config="config",
               path="chemin", add="ajouter", remove="supprimer", rename="renommer",
               plugin="plugin", language="langue", reset="reinitialiser", shell="shell"),
    "de": dict(version="--version", help="hilfe", commands="befehle", info="info", config="config",
               path="pfad", add="hinzufuegen", remove="entfernen", rename="umbenennen",
               plugin="plugin", language="sprache", reset="zuruecksetzen", shell="shell"),
    "pt": dict(version="--version", help="ajuda", commands="comandos", info="info", config="config",
               path="caminho", add="adicionar", remove="remover", rename="renomear",
               plugin="plugin", language="idioma", reset="repor", shell="shell"),
}
EXTRA_CMD = {"version": ["-v", "version", "versione", "versao"],
             "help": ["--help", "-h", "-?", "/?", "help"],
             "commands": ["list", "lista", "liste"]}
# ogni nome, in qualsiasi lingua, e' accettato: puoi sempre tornare indietro
ALIAS_CMD = {norm(nome): idc for l in LINGUE for idc, nome in CMD[l].items()}
ALIAS_CMD.update({norm(n): idc for idc, lista in EXTRA_CMD.items() for n in lista})
RISERVATI = set(ALIAS_CMD)

# prefissi delle azioni:  esegui / apri / cerca
PREFISSI = {"it": ("esegui", "apri", "cerca"), "en": ("run", "open", "find"),
            "es": ("ejecutar", "abrir", "buscar"), "fr": ("executer", "ouvrir", "chercher"),
            "de": ("ausfuehren", "oeffnen", "suchen"), "pt": ("executar", "abrir", "procurar")}
PREFISSO_ALIAS = {norm(p): i for l in LINGUE for i, p in enumerate(PREFISSI[l])}

# parole magiche: {utente} {ora} {data} {sistema} {cartella}
SEGNAPOSTO = {"it": ("utente", "ora", "data", "sistema", "cartella"),
              "en": ("user", "time", "date", "system", "folder"),
              "es": ("usuario", "hora", "fecha", "sistema", "carpeta"),
              "fr": ("utilisateur", "heure", "date", "systeme", "dossier"),
              "de": ("benutzer", "uhrzeit", "datum", "system", "ordner"),
              "pt": ("usuario", "hora", "data", "sistema", "pasta")}
TIPI_SEGNAPOSTO = ("user", "time", "date", "system", "folder")
SEGNAPOSTO_ALIAS = {norm(n): TIPI_SEGNAPOSTO[i] for l in LINGUE for i, n in enumerate(SEGNAPOSTO[l])}
SEGNAPOSTO_ALIAS.update({"utilizador": "user", "args": "args", "q": "q"})

# chiavi del file di configurazione
CANON = ("nome", "versione", "autore", "descrizione", "saluto", "lingua")
CHIAVI = {"it": ("nome", "versione", "autore", "descrizione", "saluto", "lingua"),
          "en": ("name", "version", "author", "description", "greeting", "language"),
          "es": ("nombre", "version", "autor", "descripcion", "saludo", "idioma"),
          "fr": ("nom", "version", "auteur", "description", "salutation", "langue"),
          "de": ("name", "version", "autor", "beschreibung", "begruessung", "sprache"),
          "pt": ("nome", "versao", "autor", "descricao", "saudacao", "idioma")}
CHIAVE_ALIAS = {norm(k): c for l in LINGUE for k, c in zip(CHIAVI[l], CANON)}
SEZIONE = {"it": "comandi", "en": "commands", "es": "comandos",
           "fr": "commandes", "de": "befehle", "pt": "comandos"}
SEZIONI = {norm(s) for s in SEZIONE.values()}

W_EXIT = {"it": "esci", "en": "exit", "es": "salir", "fr": "quitter", "de": "beenden", "pt": "sair"}
PAROLE_ESCI = {"esci", "exit", "quit", "salir", "sortir", "quitter", "beenden", "sair"}
PAROLE_SI = {"s", "si", "y", "yes", "j", "ja", "o", "oui", "sim"}
PAROLE_APRI = {norm(p[1]) for p in PREFISSI.values()}
FUNZIONI_PLUGIN = ("esegui", "run")
DESCRIZIONI_PLUGIN = ("DESCRIZIONE", "DESCRIPTION")

DEFAULT_VALORI = {
    "it": dict(nome="Mio Tool", versione="1.0.0", autore="Il tuo nome",
               descrizione="Il mio primo programma da terminale",
               saluto='Ciao {utente}! Scrivi "aiuto" per vedere cosa so fare.'),
    "en": dict(nome="My Tool", versione="1.0.0", autore="Your name",
               descrizione="My first terminal program",
               saluto='Hello {user}! Type "help" to see what I can do.'),
    "es": dict(nome="Mi Herramienta", versione="1.0.0", autore="Tu nombre",
               descrizione="Mi primer programa de terminal",
               saluto='¡Hola {usuario}! Escribe "ayuda" para ver lo que sé hacer.'),
    "fr": dict(nome="Mon Outil", versione="1.0.0", autore="Ton nom",
               descrizione="Mon premier programme de terminal",
               saluto='Salut {utilisateur} ! Tape "aide" pour voir ce que je sais faire.'),
    "de": dict(nome="Mein Werkzeug", versione="1.0.0", autore="Dein Name",
               descrizione="Mein erstes Terminal-Programm",
               saluto='Hallo {benutzer}! Gib "hilfe" ein, um zu sehen, was ich kann.'),
    "pt": dict(nome="Minha Ferramenta", versione="1.0.0", autore="O teu nome",
               descrizione="O meu primeiro programa de terminal",
               saluto='Olá {usuario}! Escreve "ajuda" para ver o que sei fazer.'),
}

# comandi di esempio (stesso ordine in tutte le lingue)
SAMPLE = {
    "it": [("ciao", "Ciao {utente}, che bello vederti!"), ("orario", "Sono le {ora} del {data}"),
           ("eco", "Hai scritto: {args}"), ("sito", "apri: https://example.com"),
           ("search", "cerca: https://www.google.com/search?q={q}"),
           ("yt", "cerca: https://www.youtube.com/results?search_query={q}")],
    "en": [("hello", "Hello {user}, nice to see you!"), ("time", "It is {time} on {date}"),
           ("echo", "You wrote: {args}"), ("site", "open: https://example.com"),
           ("search", "find: https://www.google.com/search?q={q}"),
           ("yt", "find: https://www.youtube.com/results?search_query={q}")],
    "es": [("hola", "¡Hola {usuario}, qué alegría verte!"), ("hora", "Son las {hora} del {fecha}"),
           ("eco", "Has escrito: {args}"), ("sitio", "abrir: https://example.com"),
           ("busca", "buscar: https://www.google.com/search?q={q}"),
           ("yt", "buscar: https://www.youtube.com/results?search_query={q}")],
    "fr": [("salut", "Salut {utilisateur}, content de te voir !"), ("heure", "Il est {heure} le {date}"),
           ("echo", "Tu as écrit : {args}"), ("site", "ouvrir: https://example.com"),
           ("recherche", "chercher: https://www.google.com/search?q={q}"),
           ("yt", "chercher: https://www.youtube.com/results?search_query={q}")],
    "de": [("hallo", "Hallo {benutzer}, schön dich zu sehen!"), ("uhrzeit", "Es ist {uhrzeit} am {datum}"),
           ("echo", "Du hast geschrieben: {args}"), ("webseite", "oeffnen: https://example.com"),
           ("suche", "suchen: https://www.google.com/search?q={q}"),
           ("yt", "suchen: https://www.youtube.com/results?search_query={q}")],
    "pt": [("ola", "Olá {usuario}, que bom ver-te!"), ("horas", "São {hora} de {data}"),
           ("eco", "Escreveste: {args}"), ("site", "abrir: https://example.com"),
           ("pesquisa", "procurar: https://www.google.com/search?q={q}"),
           ("yt", "procurar: https://www.youtube.com/results?search_query={q}")],
}

HEADER = {
"it": r"""# =====================================================
#   FILE DI CONFIGURAZIONE  -  si modifica con il Blocco note
# =====================================================
# Le righe che iniziano con # sono commenti e vengono ignorate.
# Dopo aver modificato, salva il file. Non serve altro!
#
# I COMANDI (sezione [comandi])          formato:   parola = cosa deve fare
#   Rispondere con un testo:        ciao = Ciao {utente}!
#   Aprire un sito/file/cartella:   sito = apri: https://example.com
#   Cercare quello che scrivi:      search = cerca: https://www.google.com/search?q={q}
#   Eseguire un comando del PC:     elenco = esegui: dir        (Linux: ls)
#
# Parole magiche: {utente} {ora} {data} {sistema} {cartella}
#   {args} = quello che scrivi dopo il comando
#   {q}    = come {args}, pronto per un indirizzo web      \n = va a capo
""",
"en": r"""# =====================================================
#   SETTINGS FILE  -  edit it with Notepad (or any text editor)
# =====================================================
# Lines starting with # are comments and are ignored.
# After editing, save the file. Nothing else needed!
#
# COMMANDS (section [commands])          format:   word = what it should do
#   Reply with a text:              hello = Hello {user}!
#   Open a site/file/folder:        site = open: https://example.com
#   Search what you type:           search = find: https://www.google.com/search?q={q}
#   Run a computer command:         files = run: dir        (Linux: ls)
#
# Magic words: {user} {time} {date} {system} {folder}
#   {args} = what you type after the command
#   {q}    = like {args}, ready for a web address      \n = new line
""",
"es": r"""# =====================================================
#   ARCHIVO DE CONFIGURACIÓN  -  se edita con el Bloc de notas
# =====================================================
# Las líneas que empiezan por # son comentarios y se ignoran.
# Después de editar, guarda el archivo. ¡No hace falta nada más!
#
# LOS COMANDOS (sección [comandos])      formato:   palabra = qué debe hacer
#   Responder con un texto:         hola = ¡Hola {usuario}!
#   Abrir un sitio/archivo/carpeta: sitio = abrir: https://example.com
#   Buscar lo que escribas:         busca = buscar: https://www.google.com/search?q={q}
#   Ejecutar un comando del PC:     archivos = ejecutar: dir        (Linux: ls)
#
# Palabras mágicas: {usuario} {hora} {fecha} {sistema} {carpeta}
#   {args} = lo que escribes después del comando
#   {q}    = como {args}, listo para una dirección web      \n = salto de línea
""",
"fr": r"""# =====================================================
#   FICHIER DE CONFIGURATION  -  à modifier avec le Bloc-notes
# =====================================================
# Les lignes qui commencent par # sont des commentaires, elles sont ignorées.
# Après modification, enregistre le fichier. Rien d'autre à faire !
#
# LES COMMANDES (section [commandes])    format :   mot = ce qu'elle doit faire
#   Répondre avec un texte :          salut = Salut {utilisateur} !
#   Ouvrir un site/fichier/dossier :  site = ouvrir: https://example.com
#   Chercher ce que tu écris :        recherche = chercher: https://www.google.com/search?q={q}
#   Lancer une commande du PC :       fichiers = executer: dir        (Linux : ls)
#
# Mots magiques : {utilisateur} {heure} {date} {systeme} {dossier}
#   {args} = ce que tu écris après la commande
#   {q}    = comme {args}, prêt pour une adresse web      \n = retour à la ligne
""",
"de": r"""# =====================================================
#   KONFIGURATIONSDATEI  -  mit dem Editor bearbeiten
# =====================================================
# Zeilen, die mit # beginnen, sind Kommentare und werden ignoriert.
# Nach dem Bearbeiten die Datei speichern. Mehr ist nicht nötig!
#
# DIE BEFEHLE (Abschnitt [befehle])      Format:   Wort = was passieren soll
#   Mit einem Text antworten:           hallo = Hallo {benutzer}!
#   Webseite/Datei/Ordner öffnen:       webseite = oeffnen: https://example.com
#   Suchen, was du eingibst:            suche = suchen: https://www.google.com/search?q={q}
#   Einen Computerbefehl ausführen:     dateien = ausfuehren: dir        (Linux: ls)
#
# Zauberwörter: {benutzer} {uhrzeit} {datum} {system} {ordner}
#   {args} = was du nach dem Befehl eingibst
#   {q}    = wie {args}, fertig für eine Webadresse      \n = Zeilenumbruch
""",
"pt": r"""# =====================================================
#   FICHEIRO DE CONFIGURAÇÃO  -  edita com o Bloco de notas
# =====================================================
# As linhas que começam por # são comentários e são ignoradas.
# Depois de editar, guarda o ficheiro. Não é preciso mais nada!
#
# OS COMANDOS (secção [comandos])        formato:   palavra = o que deve fazer
#   Responder com um texto:         ola = Olá {usuario}!
#   Abrir um site/ficheiro/pasta:   site = abrir: https://example.com
#   Pesquisar o que escreves:       pesquisa = procurar: https://www.google.com/search?q={q}
#   Executar um comando do PC:      ficheiros = executar: dir        (Linux: ls)
#
# Palavras mágicas: {usuario} {hora} {data} {sistema} {pasta}
#   {args} = o que escreves depois do comando
#   {q}    = como {args}, pronto para um endereço web      \n = nova linha
""",
}

# ---------------------------------------------------------------------
#  Messaggi (chiave | it | en | es | fr | de | pt).  $n = nome del comando
# ---------------------------------------------------------------------
_TESTI = r"""
use|Uso:|Usage:|Uso:|Utilisation :|Verwendung:|Uso:
a_cmd|<comando>|<command>|<comando>|<commande>|<Befehl>|<comando>
base|Comandi base:|Basic commands:|Comandos básicos:|Commandes de base :|Grundbefehle:|Comandos básicos:
yours|I tuoi comandi:|Your commands:|Tus comandos:|Tes commandes :|Deine Befehle:|Os teus comandos:
yourplug|I tuoi plugin:|Your plugins:|Tus plugins:|Tes plugins :|Deine Plugins:|Os teus plugins:
see_help|Scrivi '$n $c_help' per l'elenco dei comandi.|Type '$n $c_help' for the list of commands.|Escribe '$n $c_help' para ver la lista de comandos.|Tape '$n $c_help' pour voir la liste des commandes.|Gib '$n $c_help' ein, um die Befehle zu sehen.|Escreve '$n $c_help' para ver a lista de comandos.
d_version|mostra la versione|show the version|muestra la versión|affiche la version|zeigt die Version an|mostra a versão
d_help|mostra questo aiuto|show this help|muestra esta ayuda|affiche cette aide|zeigt diese Hilfe an|mostra esta ajuda
d_info|informazioni sul programma|information about the program|información del programa|informations sur le programme|Informationen zum Programm|informações sobre o programa
d_commands|elenca i tuoi comandi personalizzati|list your custom commands|lista tus comandos personalizados|liste tes commandes personnalisées|listet deine eigenen Befehle auf|lista os teus comandos personalizados
d_config|apre il file di configurazione (modifica qui!)|open the settings file (edit here!)|abre el archivo de configuración (¡edita aquí!)|ouvre le fichier de configuration (modifie ici !)|öffnet die Konfigurationsdatei (hier ändern!)|abre o ficheiro de configuração (edita aqui!)
d_path|mostra dove si trova il file di configurazione|show where the settings file is|muestra dónde está el archivo de configuración|montre où se trouve le fichier de configuration|zeigt, wo die Konfigurationsdatei liegt|mostra onde está o ficheiro de configuração
d_add|crea un tuo comando al volo|create your own command on the fly|crea un comando propio al instante|crée ta propre commande à la volée|erstellt sofort einen eigenen Befehl|cria um comando teu na hora
d_remove|cancella un tuo comando|delete one of your commands|borra uno de tus comandos|supprime une de tes commandes|löscht einen deiner Befehle|apaga um dos teus comandos
d_rename|cambia il nome con cui richiami il programma|change the name you use to call the program|cambia el nombre con el que llamas al programa|change le nom avec lequel tu appelles le programme|ändert den Namen, mit dem du das Programm aufrufst|muda o nome com que chamas o programa
d_plugin|funzioni scritte in Python (esempi inclusi)|functions written in Python (examples included)|funciones escritas en Python (con ejemplos)|fonctions écrites en Python (exemples inclus)|in Python geschriebene Funktionen (mit Beispielen)|funções escritas em Python (com exemplos)
d_language|cambia la lingua del programma|change the program language|cambia el idioma del programa|change la langue du programme|ändert die Sprache des Programms|muda o idioma do programa
d_reset|ripristina la configurazione di fabbrica|restore factory settings|restablece la configuración de fábrica|rétablit la configuration d'usine|stellt die Werkseinstellungen wieder her|repõe a configuração de fábrica
d_shell|modalità interattiva (scrivi '$w_exit' per uscire)|interactive mode (type '$w_exit' to quit)|modo interactivo (escribe '$w_exit' para salir)|mode interactif (tape '$w_exit' pour quitter)|interaktiver Modus ('$w_exit' zum Beenden)|modo interativo (escreve '$w_exit' para sair)
a_add|<nome> <cosa fa>|<name> <what it does>|<nombre> <qué hace>|<nom> <ce qu'elle fait>|<Name> <Aktion>|<nome> <o que faz>
a_remove|<nome>|<name>|<nombre>|<nom>|<Name>|<nome>
a_rename|<nuovonome>|<newname>|<nuevonombre>|<nouveaunom>|<neuername>|<novonome>
a_language|<lingua>|<language>|<idioma>|<langue>|<Sprache>|<idioma>
l_name|Nome|Name|Nombre|Nom|Name|Nome
l_version|Versione|Version|Versión|Version|Version|Versão
l_author|Autore|Author|Autor|Auteur|Autor|Autor
l_desc|Descrizione|Description|Descripción|Description|Beschreibung|Descrição
l_command|Comando|Command|Comando|Commande|Befehl|Comando
l_system|Sistema|System|Sistema|Système|System|Sistema
l_config|Config|Config|Config|Config|Config|Config
l_plugin|Plugin|Plugin|Plugin|Plugin|Plugin|Plugin
l_lang|Lingua|Language|Idioma|Langue|Sprache|Idioma
no_cmds|Non hai ancora comandi. Prova:  $n $c_add ciao Ciao a tutti!|You have no commands yet. Try:  $n $c_add hello Hello everyone!|Aún no tienes comandos. Prueba:  $n $c_add hola ¡Hola a todos!|Tu n'as pas encore de commandes. Essaie :  $n $c_add salut Salut tout le monde !|Du hast noch keine Befehle. Probiere:  $n $c_add hallo Hallo zusammen!|Ainda não tens comandos. Experimenta:  $n $c_add ola Olá a todos!
opening|Apro: $p|Opening: $p|Abriendo: $p|Ouverture : $p|Öffne: $p|A abrir: $p
examples|Esempi:|Examples:|Ejemplos:|Exemples :|Beispiele:|Exemplos:
add_ex1|$n $c_add saluto Buongiorno {utente}!|$n $c_add greeting Good morning {user}!|$n $c_add saludo ¡Buenos días {usuario}!|$n $c_add salutation Bonjour {utilisateur} !|$n $c_add gruss Guten Morgen {benutzer}!|$n $c_add saudacao Bom dia {usuario}!
add_bad|'$name' è un comando di base, scegli un altro nome.|'$name' is a built-in command, choose another name.|'$name' es un comando básico, elige otro nombre.|'$name' est une commande de base, choisis un autre nom.|'$name' ist ein Grundbefehl, wähle einen anderen Namen.|'$name' é um comando básico, escolhe outro nome.
add_word|Il nome del comando deve essere una sola parola, senza '='.|The command name must be a single word, without '='.|El nombre del comando debe ser una sola palabra, sin '='.|Le nom de la commande doit être un seul mot, sans '='.|Der Befehlsname muss ein einzelnes Wort ohne '=' sein.|O nome do comando deve ser uma só palavra, sem '='.
save_err|Non riesco a salvare: $e|I can't save: $e|No puedo guardar: $e|Impossible d'enregistrer : $e|Speichern nicht möglich: $e|Não consigo guardar: $e
add_ok|Fatto! Ora puoi usare:  $n $name|Done! Now you can use:  $n $name|¡Hecho! Ahora puedes usar:  $n $name|C'est fait ! Tu peux maintenant utiliser :  $n $name|Fertig! Jetzt kannst du verwenden:  $n $name|Feito! Agora podes usar:  $n $name
removed|Comando '$name' rimosso.|Command '$name' removed.|Comando '$name' eliminado.|Commande '$name' supprimée.|Befehl '$name' entfernt.|Comando '$name' removido.
not_exist|Il comando '$name' non esiste.|The command '$name' doesn't exist.|El comando '$name' no existe.|La commande '$name' n'existe pas.|Der Befehl '$name' existiert nicht.|O comando '$name' não existe.
unknown|Comando '$cmd' non riconosciuto.|Command '$cmd' not recognized.|Comando '$cmd' no reconocido.|Commande '$cmd' non reconnue.|Befehl '$cmd' nicht erkannt.|Comando '$cmd' não reconhecido.
maybe|Forse intendevi: $s|Did you mean: $s|¿Quisiste decir: $s?|Tu voulais dire : $s ?|Meintest du: $s|Querias dizer: $s?
need_q|Scrivi cosa cercare, ad esempio:  $n $cmd gatti simpatici|Type what to search for, for example:  $n $cmd funny cats|Escribe qué buscar, por ejemplo:  $n $cmd gatos graciosos|Écris ce qu'il faut chercher, par exemple :  $n $cmd chats drôles|Schreibe, wonach gesucht werden soll, zum Beispiel:  $n $cmd lustige Katzen|Escreve o que procurar, por exemplo:  $n $cmd gatos engraçados
no_browser|Non trovo un browser. Apri questo indirizzo:|I can't find a browser. Open this address:|No encuentro un navegador. Abre esta dirección:|Je ne trouve pas de navigateur. Ouvre cette adresse :|Ich finde keinen Browser. Öffne diese Adresse:|Não encontro um navegador. Abre este endereço:
cant_open|Non riesco ad aprirlo da solo. Percorso:|I can't open it automatically. Path:|No puedo abrirlo automáticamente. Ruta:|Impossible de l'ouvrir automatiquement. Chemin :|Ich kann es nicht automatisch öffnen. Pfad:|Não consigo abrir automaticamente. Caminho:
open_hand|Apri a mano questo file con un editor di testo:|Open this file by hand with a text editor:|Abre este archivo a mano con un editor de texto:|Ouvre ce fichier à la main avec un éditeur de texte :|Öffne diese Datei von Hand mit einem Texteditor:|Abre este ficheiro manualmente com um editor de texto:
cfg_fail|Non riesco a creare il file di configurazione: $e|I can't create the settings file: $e|No puedo crear el archivo de configuración: $e|Impossible de créer le fichier de configuration : $e|Die Konfigurationsdatei kann nicht erstellt werden: $e|Não consigo criar o ficheiro de configuração: $e
rn_ex|Esempio:  $n $c_rename ciao   (poi lo richiami con: ciao --version)|Example:  $n $c_rename hello   (then call it with: hello --version)|Ejemplo:  $n $c_rename hola   (luego lo llamas con: hola --version)|Exemple :  $n $c_rename salut   (ensuite appelle-le avec : salut --version)|Beispiel:  $n $c_rename hallo   (danach rufst du es auf mit: hallo --version)|Exemplo:  $n $c_rename ola   (depois chamas com: ola --version)
rn_bad|Il nome può contenere solo lettere, numeri, - e _ (niente spazi o punti).|The name can only contain letters, numbers, - and _ (no spaces or dots).|El nombre solo puede contener letras, números, - y _ (sin espacios ni puntos).|Le nom ne peut contenir que des lettres, des chiffres, - et _ (pas d'espaces ni de points).|Der Name darf nur Buchstaben, Zahlen, - und _ enthalten (keine Leerzeichen oder Punkte).|O nome só pode conter letras, números, - e _ (sem espaços nem pontos).
rn_script1|Stai usando il file mytool.py, non il programma installato.|You are running the mytool.py file, not the installed program.|Estás usando el archivo mytool.py, no el programa instalado.|Tu utilises le fichier mytool.py, pas le programme installé.|Du benutzt die Datei mytool.py, nicht das installierte Programm.|Estás a usar o ficheiro mytool.py, não o programa instalado.
rn_script2|Rinominare funziona dall'eseguibile installato (.exe o file Linux).|Renaming works from the installed executable (.exe or Linux file).|Renombrar funciona desde el ejecutable instalado (.exe o archivo de Linux).|Renommer fonctionne depuis l'exécutable installé (.exe ou fichier Linux).|Umbenennen funktioniert mit der installierten ausführbaren Datei (.exe oder Linux-Datei).|Renomear funciona a partir do executável instalado (.exe ou ficheiro Linux).
rn_script3|In alternativa ricostruiscilo con il nuovo nome:  build_xxx $a_rename|Alternatively, rebuild it with the new name:  build_xxx $a_rename|También puedes reconstruirlo con el nuevo nombre:  build_xxx $a_rename|Sinon, reconstruis-le avec le nouveau nom :  build_xxx $a_rename|Oder baue es mit dem neuen Namen neu:  build_xxx $a_rename|Em alternativa, reconstrói-o com o novo nome:  build_xxx $a_rename
rn_same|Si chiama già così.|It already has that name.|Ya se llama así.|Il porte déjà ce nom.|Es heißt schon so.|Já tem esse nome.
rn_prog|Sul computer esiste già un programma chiamato '$name': scegli un altro nome.|A program called '$name' already exists on this computer: choose another name.|Ya existe un programa llamado '$name' en el equipo: elige otro nombre.|Un programme nommé '$name' existe déjà sur l'ordinateur : choisis un autre nom.|Auf dem Computer gibt es schon ein Programm namens '$name': wähle einen anderen Namen.|Já existe um programa chamado '$name' neste computador: escolhe outro nome.
rn_file|Esiste già un file '$name' in quella cartella.|A file '$name' already exists in that folder.|Ya existe un archivo '$name' en esa carpeta.|Un fichier '$name' existe déjà dans ce dossier.|In diesem Ordner gibt es schon eine Datei '$name'.|Já existe um ficheiro '$name' nessa pasta.
rn_perm|Non ho il permesso di rinominare il programma in questa cartella.|I don't have permission to rename the program in this folder.|No tengo permiso para renombrar el programa en esta carpeta.|Je n'ai pas la permission de renommer le programme dans ce dossier.|Ich habe keine Berechtigung, das Programm in diesem Ordner umzubenennen.|Não tenho permissão para renomear o programa nesta pasta.
rn_admin|Apri il prompt dei comandi come amministratore e riprova (il programma è in una cartella protetta).|Open the command prompt as administrator and try again (the program is in a protected folder).|Abre el símbolo del sistema como administrador e inténtalo de nuevo (el programa está en una carpeta protegida).|Ouvre l'invite de commandes en tant qu'administrateur et réessaie (le programme est dans un dossier protégé).|Öffne die Eingabeaufforderung als Administrator und versuche es erneut (das Programm liegt in einem geschützten Ordner).|Abre a linha de comandos como administrador e tenta de novo (o programa está numa pasta protegida).
rn_sudo|Riprova con:  sudo $p $c_rename $new|Try again with:  sudo $p $c_rename $new|Inténtalo de nuevo con:  sudo $p $c_rename $new|Réessaie avec :  sudo $p $c_rename $new|Versuche es erneut mit:  sudo $p $c_rename $new|Tenta de novo com:  sudo $p $c_rename $new
rn_err|Non riesco a rinominare: $e|I can't rename: $e|No puedo renombrar: $e|Impossible de renommer : $e|Umbenennen nicht möglich: $e|Não consigo renomear: $e
rn_cfg_exists|Nota: esiste già una configurazione per '$new', uso quella.|Note: a configuration for '$new' already exists, I'll use that one.|Nota: ya existe una configuración para '$new', uso esa.|Note : une configuration pour '$new' existe déjà, j'utilise celle-là.|Hinweis: Für '$new' gibt es schon eine Konfiguration, ich verwende sie.|Nota: já existe uma configuração para '$new', uso essa.
rn_cfg_fail|Non sono riuscito a spostare la configurazione da $p|I couldn't move the configuration from $p|No pude mover la configuración desde $p|Je n'ai pas pu déplacer la configuration depuis $p|Ich konnte die Konfiguration nicht von $p verschieben|Não consegui mover a configuração de $p
rn_done|Fatto! Da ora scrivi:  $new --version|Done! From now on type:  $new --version|¡Hecho! A partir de ahora escribe:  $new --version|C'est fait ! Désormais tape :  $new --version|Fertig! Ab jetzt gib ein:  $new --version|Feito! A partir de agora escreve:  $new --version
rn_done2|(il vecchio nome '$old' non funziona più)|(the old name '$old' no longer works)|(el nombre anterior '$old' ya no funciona)|(l'ancien nom '$old' ne fonctionne plus)|(der alte Name '$old' funktioniert nicht mehr)|(o nome antigo '$old' já não funciona)
pl_folder|Cartella plugin: $p|Plugin folder: $p|Carpeta de plugins: $p|Dossier des plugins : $p|Plugin-Ordner: $p|Pasta de plugins: $p
pl_expl|Un plugin è un file .py: il nome del file è il nome del comando.|A plugin is a .py file: the file name is the command name.|Un plugin es un archivo .py: el nombre del archivo es el nombre del comando.|Un plugin est un fichier .py : le nom du fichier est le nom de la commande.|Ein Plugin ist eine .py-Datei: der Dateiname ist der Befehlsname.|Um plugin é um ficheiro .py: o nome do ficheiro é o nome do comando.
pl_none|Non ci sono plugin. Copia qui un file .py (vedi LEGGIMI.txt).|There are no plugins. Copy a .py file here (see LEGGIMI.txt).|No hay plugins. Copia aquí un archivo .py (mira LEGGIMI.txt).|Il n'y a aucun plugin. Copie ici un fichier .py (voir LEGGIMI.txt).|Es gibt keine Plugins. Kopiere eine .py-Datei hierher (siehe LEGGIMI.txt).|Não há plugins. Copia aqui um ficheiro .py (vê LEGGIMI.txt).
pl_opening|Apro la cartella: $p|Opening the folder: $p|Abriendo la carpeta: $p|Ouverture du dossier : $p|Öffne den Ordner: $p|A abrir a pasta: $p
pl_hint|Per aprire la cartella:  $n $c_plugin $w_open|To open the folder:  $n $c_plugin $w_open|Para abrir la carpeta:  $n $c_plugin $w_open|Pour ouvrir le dossier :  $n $c_plugin $w_open|Um den Ordner zu öffnen:  $n $c_plugin $w_open|Para abrir a pasta:  $n $c_plugin $w_open
pl_nofn|Il plugin '$name' non contiene la funzione '$fn'.|The plugin '$name' doesn't contain the function '$fn'.|El plugin '$name' no contiene la función '$fn'.|Le plugin '$name' ne contient pas la fonction '$fn'.|Das Plugin '$name' enthält die Funktion '$fn' nicht.|O plugin '$name' não contém a função '$fn'.
pl_err|Errore nel plugin '$name': $e|Error in plugin '$name': $e|Error en el plugin '$name': $e|Erreur dans le plugin '$name' : $e|Fehler im Plugin '$name': $e|Erro no plugin '$name': $e
rs_q|Questo cancella TUTTE le tue personalizzazioni. Continuare? (s/N)|This deletes ALL your customizations. Continue? (y/N)|Esto borra TODAS tus personalizaciones. ¿Continuar? (s/N)|Cela efface TOUTES tes personnalisations. Continuer ? (o/N)|Das löscht ALLE deine Anpassungen. Fortfahren? (j/N)|Isto apaga TODAS as tuas personalizações. Continuar? (s/N)
rs_ok|Configurazione ripristinata.|Configuration restored.|Configuración restablecida.|Configuration rétablie.|Konfiguration wiederhergestellt.|Configuração reposta.
rs_no|Annullato.|Cancelled.|Cancelado.|Annulé.|Abgebrochen.|Cancelado.
sh_banner|$name $ver - modalità interattiva. Scrivi '$w_exit' per uscire.|$name $ver - interactive mode. Type '$w_exit' to quit.|$name $ver - modo interactivo. Escribe '$w_exit' para salir.|$name $ver - mode interactif. Tape '$w_exit' pour quitter.|$name $ver - interaktiver Modus. Gib '$w_exit' zum Beenden ein.|$name $ver - modo interativo. Escreve '$w_exit' para sair.
lg_cur|Lingua attuale: $cur|Current language: $cur|Idioma actual: $cur|Langue actuelle : $cur|Aktuelle Sprache: $cur|Idioma atual: $cur
lg_avail|Lingue disponibili:|Available languages:|Idiomas disponibles:|Langues disponibles :|Verfügbare Sprachen:|Idiomas disponíveis:
lg_ex|Esempio:  $n $c_language inglese|Example:  $n $c_language italian|Ejemplo:  $n $c_language ingles|Exemple :  $n $c_language anglais|Beispiel:  $n $c_language englisch|Exemplo:  $n $c_language ingles
lg_bad|Lingua '$x' non riconosciuta.|Language '$x' not recognized.|Idioma '$x' no reconocido.|Langue '$x' non reconnue.|Sprache '$x' nicht erkannt.|Idioma '$x' não reconhecido.
lg_same|Il programma è già in: $lang|The program is already in: $lang|El programa ya está en: $lang|Le programme est déjà en : $lang|Das Programm läuft bereits in: $lang|O programa já está em: $lang
lg_done|Fatto! Ora il programma parla: $lang|Done! The program now speaks: $lang|¡Hecho! Ahora el programa habla: $lang|C'est fait ! Le programme parle maintenant : $lang|Fertig! Das Programm spricht jetzt: $lang|Feito! O programa agora fala: $lang
lg_backup|Copia di sicurezza della configurazione precedente: $p|Backup of the previous configuration: $p|Copia de seguridad de la configuración anterior: $p|Sauvegarde de la configuration précédente : $p|Sicherung der vorherigen Konfiguration: $p|Cópia de segurança da configuração anterior: $p
lg_note|Nota: il nome del comando nel terminale ('$n') non cambia; per cambiarlo usa:  $n $c_rename $a_rename|Note: the command name in the terminal ('$n') doesn't change; to change it use:  $n $c_rename $a_rename|Nota: el nombre del comando en la terminal ('$n') no cambia; para cambiarlo usa:  $n $c_rename $a_rename|Note : le nom de la commande dans le terminal ('$n') ne change pas ; pour le changer utilise :  $n $c_rename $a_rename|Hinweis: Der Befehlsname im Terminal ('$n') ändert sich nicht; zum Ändern verwende:  $n $c_rename $a_rename|Nota: o nome do comando no terminal ('$n') não muda; para o mudar usa:  $n $c_rename $a_rename
"""

# testi degli esempi di plugin per le lingue diverse dall'italiano (en|es|fr|de|pt)
_TESTI_PLUGIN = r"""
dice_file|dice|dado|lancerde|wuerfel|dado
dice_hdr|# EXAMPLE PLUGIN\n# The file name (dice) is the command name:  mytool dice   /   mytool dice 20\n# Write any Python code below. The function "run" receives the list of words\n# typed after the command and returns the text to show.|# PLUGIN DE EJEMPLO\n# El nombre del archivo (dado) es el nombre del comando:  mytool dado   /   mytool dado 20\n# Abajo puedes escribir cualquier código Python. La función "run" recibe la lista\n# de palabras escritas después del comando y devuelve el texto a mostrar.|# PLUGIN D'EXEMPLE\n# Le nom du fichier (lancerde) est le nom de la commande :  mytool lancerde   /   mytool lancerde 20\n# Écris ci-dessous n'importe quel code Python. La fonction "run" reçoit la liste des mots\n# tapés après la commande et renvoie le texte à afficher.|# BEISPIEL-PLUGIN\n# Der Dateiname (wuerfel) ist der Befehlsname:  mytool wuerfel   /   mytool wuerfel 20\n# Unten kannst du beliebigen Python-Code schreiben. Die Funktion "run" erhält die Liste der\n# nach dem Befehl getippten Wörter und gibt den anzuzeigenden Text zurück.|# PLUGIN DE EXEMPLO\n# O nome do ficheiro (dado) é o nome do comando:  mytool dado   /   mytool dado 20\n# Em baixo podes escrever qualquer código Python. A função "run" recebe a lista das\n# palavras escritas depois do comando e devolve o texto a mostrar.
dice_desc|Roll a die (optional: number of sides, e.g. dice 20)|Tira un dado (opcional: cuántas caras, p. ej. dado 20)|Lance un dé (facultatif : nombre de faces, ex. lancerde 20)|Würfelt (optional: Anzahl der Seiten, z. B. wuerfel 20)|Lança um dado (opcional: número de faces, ex. dado 20)
dice_msg|Die with {faces} sides: {result}|Dado de {faces} caras: {result}|Dé à {faces} faces : {result}|Würfel mit {faces} Seiten: {result}|Dado de {faces} faces: {result}
find_file|findfile|buscaarchivo|trouverfichier|dateisuche|procurarficheiro
find_hdr|# EXAMPLE PLUGIN: a real search.\n# Usage:  mytool findfile invoice\n# Looks for files and folders whose name contains the word, starting from the current folder.|# PLUGIN DE EJEMPLO: una búsqueda real.\n# Uso:  mytool buscaarchivo factura\n# Busca archivos y carpetas cuyo nombre contiene la palabra, desde la carpeta actual.|# PLUGIN D'EXEMPLE : une vraie recherche.\n# Utilisation :  mytool trouverfichier facture\n# Cherche les fichiers et dossiers dont le nom contient le mot, depuis le dossier courant.|# BEISPIEL-PLUGIN: eine echte Suche.\n# Verwendung:  mytool dateisuche rechnung\n# Sucht Dateien und Ordner, deren Name das Wort enthält, ab dem aktuellen Ordner.|# PLUGIN DE EXEMPLO: uma pesquisa a sério.\n# Uso:  mytool procurarficheiro fatura\n# Procura ficheiros e pastas cujo nome contém a palavra, a partir da pasta atual.
find_desc|Search files by name in the current folder and subfolders|Busca archivos por nombre en la carpeta actual y subcarpetas|Cherche des fichiers par nom dans le dossier courant et ses sous-dossiers|Sucht Dateien nach Namen im aktuellen Ordner und in Unterordnern|Procura ficheiros por nome na pasta atual e subpastas
find_need|Type what to look for, for example:  findfile invoice|Escribe qué buscar, por ejemplo:  buscaarchivo factura|Écris ce qu'il faut chercher, par exemple :  trouverfichier facture|Gib ein, wonach gesucht werden soll, zum Beispiel:  dateisuche rechnung|Escreve o que procurar, por exemplo:  procurarficheiro fatura
find_stop|... stopping at the first 50 results|... me detengo en los primeros 50 resultados|... je m'arrête aux 50 premiers résultats|... ich höre bei den ersten 50 Ergebnissen auf|... paro nos primeiros 50 resultados
find_found|Found: {found}|Encontrados: {found}|Trouvés : {found}|Gefunden: {found}|Encontrados: {found}
"""


def _tabella(testo, colonne):
    risultato = {}
    for riga in testo.strip("\n").split("\n"):
        if not riga.strip():
            continue
        campi = riga.split("|")
        assert len(campi) == len(colonne) + 1, f"riga di traduzione errata: {riga[:50]}"
        risultato[campi[0]] = dict(zip(colonne, (c.replace("\\n", "\n") for c in campi[1:])))
    return risultato


S = _tabella(_TESTI, LINGUE)
PLUGIN_TXT = _tabella(_TESTI_PLUGIN, LINGUE[1:])


def t(chiave, **kw):
    """Testo tradotto nella lingua attiva ($n = nome del comando, $c_xxx = nome dei comandi)."""
    dati = {"n": NOME_COMANDO, "w_exit": W_EXIT[LINGUA], "w_open": PREFISSI[LINGUA][1]}
    dati.update({"c_" + idc: nome for idc, nome in CMD[LINGUA].items()})
    for k in ("a_add", "a_remove", "a_rename", "a_language"):
        dati[k] = S[k][LINGUA]
    dati.update(kw)
    return Template(S[chiave][LINGUA]).safe_substitute(dati)


# ---------------------------------------------------------------- plugin di esempio
ESEMPI_IT = [
    ("dado.py", '''\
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
'''),
    ("trovafile.py", '''\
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
'''),
]

TPL_DICE = '''\
$m_hdr
import random

DESCRIPTION = "$m_desc"


def run(args):
    faces = 6
    if args and args[0].isdigit():
        faces = max(2, int(args[0]))
    result = random.randint(1, faces)
    return f"$m_msg"
'''

TPL_FIND = '''\
$m_hdr
import os

DESCRIPTION = "$m_desc"


def run(args):
    if not args:
        return "$m_need"
    word = " ".join(args).lower()
    found = 0
    for folder, subfolders, files in os.walk("."):
        subfolders[:] = [d for d in subfolders if not d.startswith(".")]
        for name in files + subfolders:
            if word in name.lower():
                print(os.path.join(folder, name))
                found += 1
                if found >= 50:
                    return "$m_stop"
    return f"$m_found"
'''


def esempi_plugin(lang):
    """[(nome_file, codice), ...] dei due plugin di esempio nella lingua data."""
    if lang == "it":
        return ESEMPI_IT
    g = lambda k: PLUGIN_TXT[k][lang]  # noqa: E731
    dado = Template(TPL_DICE).safe_substitute(m_hdr=g("dice_hdr"), m_desc=g("dice_desc"), m_msg=g("dice_msg"))
    trova = Template(TPL_FIND).safe_substitute(m_hdr=g("find_hdr"), m_desc=g("find_desc"),
                                               m_need=g("find_need"), m_stop=g("find_stop"),
                                               m_found=g("find_found"))
    return [(g("dice_file") + ".py", dado), (g("find_file") + ".py", trova)]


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


def leggi_testo(percorso):
    return percorso.read_text(encoding="utf-8-sig")


def testo_config(lang, gen, comandi):
    """Costruisce il file di configurazione nella lingua indicata."""
    righe = [HEADER[lang].rstrip("\n"), ""]
    for canon, chiave in zip(CANON, CHIAVI[lang]):
        valore = lang if canon == "lingua" else gen.get(canon, "")
        righe.append(f"{chiave} = {valore}")
    righe += ["", f"[{SEZIONE[lang]}]"]
    righe += [f"{nome} = {valore}" for nome, valore in comandi.items()]
    return "\n".join(righe) + "\n"


def crea_esempi_plugin():
    """Crea la cartella plugin con due esempi (solo se la cartella non esiste)."""
    cartella = cartella_plugin()
    if cartella.exists():
        return
    try:
        cartella.mkdir(parents=True, exist_ok=True)
        for nome, codice in esempi_plugin(LINGUA):
            (cartella / nome).write_text(codice, encoding="utf-8")
    except OSError:
        pass


def crea_config_default(percorso):
    try:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(
            testo_config(LINGUA, DEFAULT_VALORI[LINGUA], dict(SAMPLE[LINGUA])), encoding="utf-8")
    except OSError as e:
        print(t("cfg_fail", e=e))
        return
    crea_esempi_plugin()


def leggi_righe(percorso):
    try:
        return leggi_testo(percorso).splitlines()
    except OSError:
        return testo_config(LINGUA, DEFAULT_VALORI[LINGUA], dict(SAMPLE[LINGUA])).splitlines()


def carica_config():
    global LINGUA
    cfg, comandi = {}, {}
    percorso = file_config()
    if not percorso.exists():
        crea_config_default(percorso)
    sezione = ""
    for riga in leggi_righe(percorso):
        r = riga.strip()
        if not r or r.startswith(("#", ";")):
            continue
        if r.startswith("[") and r.endswith("]"):
            sezione = norm(r[1:-1])
            continue
        if "=" not in r:
            continue
        chiave, valore = (x.strip() for x in r.split("=", 1))
        if not chiave:
            continue
        if sezione in SEZIONI:
            comandi[chiave.lower()] = valore
        else:
            canon = CHIAVE_ALIAS.get(norm(chiave))
            if canon == "lingua":
                LINGUA = ALIAS_LINGUA.get(norm(valore), LINGUA)
            elif canon:
                cfg[canon] = valore
    for canon in ("nome", "versione", "autore", "descrizione", "saluto"):
        cfg.setdefault(canon, DEFAULT_VALORI[LINGUA][canon])
    return cfg, comandi


def _tipo_sezione(riga):
    """None se non e' un'intestazione di sezione; True se e' quella dei comandi."""
    s = riga.strip()
    if s.startswith("[") and s.endswith("]"):
        return norm(s[1:-1]) in SEZIONI
    return None


def _chiave_riga(riga):
    r = riga.strip()
    if r and not r.startswith(("#", ";")) and "=" in r:
        return r.split("=", 1)[0].strip().lower()
    return None


def salva_comando(nome, risposta):
    """Aggiunge (o sostituisce) un comando nella sezione dei comandi."""
    percorso = file_config()
    if not percorso.exists():
        crea_config_default(percorso)
    righe = leggi_righe(percorso)
    nuova = f"{nome} = {risposta}"
    inizio = fine = None
    for i, r in enumerate(righe):
        tipo = _tipo_sezione(r)
        if tipo is None:
            continue
        if inizio is not None and fine is None:
            fine = i
        if tipo:
            inizio = i
            fine = None
    if inizio is None:
        righe += ["", f"[{SEZIONE[LINGUA]}]", nuova]
    else:
        if fine is None:
            fine = len(righe)
        for i in range(inizio + 1, fine):
            if _chiave_riga(righe[i]) == nome:
                righe[i] = nuova
                break
        else:
            pos = fine
            while pos > inizio + 1 and not righe[pos - 1].strip():
                pos -= 1
            righe.insert(pos, nuova)
    percorso.write_text("\n".join(righe) + "\n", encoding="utf-8")


def togli_comando(nome):
    percorso = file_config()
    nuove, tolto, in_comandi = [], False, False
    for r in leggi_righe(percorso):
        tipo = _tipo_sezione(r)
        if tipo is not None:
            in_comandi = tipo
        elif in_comandi and _chiave_riga(r) == nome:
            tolto = True
            continue
        nuove.append(r)
    if tolto:
        percorso.write_text("\n".join(nuove) + "\n", encoding="utf-8")
    return tolto


# ------------------------------------------------- cambio lingua del contenuto
def traduci_segnaposto(testo, nuova):
    def cambia(m):
        tipo = SEGNAPOSTO_ALIAS.get(norm(m.group(1)))
        if tipo is None:
            return m.group(0)
        if tipo in ("args", "q"):
            return "{" + tipo + "}"
        return "{" + SEGNAPOSTO[nuova][TIPI_SEGNAPOSTO.index(tipo)] + "}"
    return re.sub(r"\{(\w+)\}", cambia, testo)


def traduci_valore(valore, nuova):
    prefisso, due_punti, resto = valore.partition(":")
    tipo = PREFISSO_ALIAS.get(norm(prefisso))
    if due_punti and tipo is not None:
        return f"{PREFISSI[nuova][tipo]}: {traduci_segnaposto(resto.strip(), nuova)}"
    return traduci_segnaposto(valore, nuova)


def traduci_comandi(comandi, nuova):
    """Traduce i comandi di esempio di fabbrica; i tuoi comandi restano uguali
    (cambiano solo i prefissi e le parole magiche)."""
    risultato = {}
    for nome, valore in comandi.items():
        for lang in LINGUE:
            if (nome, valore) in SAMPLE[lang]:
                nome, valore = SAMPLE[nuova][SAMPLE[lang].index((nome, valore))]
                break
        else:
            valore = traduci_valore(valore, nuova)
        risultato.setdefault(nome, valore)
    return risultato


def traduci_esempi_plugin(nuova):
    """Sostituisce i plugin di esempio NON modificati con quelli della nuova lingua."""
    cartella = cartella_plugin()
    if not cartella.is_dir():
        return
    for idx in range(2):
        for lang in LINGUE:
            nome, codice = esempi_plugin(lang)[idx]
            p = cartella / nome
            try:
                uguale = p.is_file() and p.read_text(encoding="utf-8") == codice
            except OSError:
                uguale = False
            if not uguale:
                continue
            if lang != nuova:
                nuovo_nome, nuovo_codice = esempi_plugin(nuova)[idx]
                p.unlink()
                if not (cartella / nuovo_nome).exists():
                    (cartella / nuovo_nome).write_text(nuovo_codice, encoding="utf-8")
            break


def applica_lingua(nuova, cfg, comandi):
    global LINGUA
    percorso = file_config()
    backup = None
    if percorso.exists():
        backup = percorso.with_name("config.backup.txt")
        shutil.copy2(percorso, backup)
    gen = dict(cfg)
    for canon in ("nome", "autore", "descrizione", "saluto"):
        if gen.get(canon) in {DEFAULT_VALORI[l][canon] for l in LINGUE}:
            gen[canon] = DEFAULT_VALORI[nuova][canon]
        elif canon == "saluto":
            gen[canon] = traduci_segnaposto(gen[canon], nuova)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(testo_config(nuova, gen, traduci_comandi(comandi, nuova)), encoding="utf-8")
    traduci_esempi_plugin(nuova)
    LINGUA = nuova
    return backup


# ------------------------------------------------------------------ utilita'
def riempi(testo, argomenti=""):
    adesso = datetime.now()
    try:
        utente = getpass.getuser()
    except Exception:
        utente = "amico"
    valori = {
        "user": utente,
        "time": adesso.strftime("%H:%M"),
        "date": adesso.strftime("%d/%m/%Y"),
        "system": platform.system(),
        "folder": os.getcwd(),
        "args": argomenti,
        "q": urllib.parse.quote_plus(argomenti),
    }

    def cambia(m):
        tipo = SEGNAPOSTO_ALIAS.get(norm(m.group(1)))
        return valori[tipo] if tipo else m.group(0)

    # una sola passata: quello che scrivi tu non viene "rielaborato"
    return re.sub(r"\{(\w+)\}", cambia, testo).replace("\\n", "\n")


def apri_predefinito(destinazione):
    """Apre un sito, un file o una cartella con il programma predefinito."""
    destinazione = str(destinazione)
    try:
        if destinazione.lower().startswith(("http://", "https://")):
            if not webbrowser.open(destinazione):
                print(f"{t('no_browser')}\n  {destinazione}")
        elif os.name == "nt":
            os.startfile(destinazione)  # noqa
        elif sys.platform == "darwin":
            subprocess.run(["open", destinazione], check=False)
        elif shutil.which("xdg-open"):
            subprocess.run(["xdg-open", destinazione], check=False)
        else:
            raise OSError("xdg-open")
    except Exception:
        print(f"{t('cant_open')}\n  {destinazione}")


def apri_in_editor(percorso):
    """Apre un file di testo nell'editor (Blocco note, gedit, nano...)."""
    if os.name == "nt" or sys.platform == "darwin" or shutil.which("xdg-open"):
        apri_predefinito(percorso)
        return
    for editor in (os.environ.get("EDITOR"), "nano", "vi"):
        if editor and shutil.which(editor):
            subprocess.run([editor, str(percorso)], check=False)
            return
    print(f"{t('open_hand')}\n  {percorso}")


# ------------------------------------------------------------------- plugin
def trova_plugin():
    cartella = cartella_plugin()
    if not cartella.is_dir():
        return {}
    trovati = {}
    for p in sorted(cartella.glob("*.py")):
        nome = norm(p.stem)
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
        funzione = next((getattr(modulo, f) for f in FUNZIONI_PLUGIN if hasattr(modulo, f)), None)
        if funzione is None:
            print(t("pl_nofn", name=nome, fn=FUNZIONI_PLUGIN[0 if LINGUA == "it" else 1]))
            return 1
        risultato = funzione(list(argomenti))
        if risultato is not None:
            print(risultato)
        return 0
    except Exception as e:
        print(t("pl_err", name=nome, e=f"{type(e).__name__}: {e}"))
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
    print(f"\n{t('use')}  {n} {t('a_cmd')}\n\n{t('base')}")
    voci = [("version", ""), ("help", ""), ("info", ""), ("commands", ""), ("config", ""),
            ("path", ""), ("add", t("a_add")), ("remove", t("a_remove")),
            ("rename", t("a_rename")), ("plugin", ""), ("language", t("a_language")),
            ("reset", ""), ("shell", "")]
    righe = [(f"{CMD[LINGUA][idc]} {args}".strip(), t("d_" + idc)) for idc, args in voci]
    larghezza = max(len(x) for x, _ in righe) + 2
    for uso, descr in righe:
        print(f"  {uso:<{larghezza}}{descr}")
    if comandi:
        print(f"\n{t('yours')}")
        for nome in sorted(comandi):
            print(f"  {nome}")
    plugin = trova_plugin()
    if plugin:
        print(f"\n{t('yourplug')}")
        for nome in plugin:
            print(f"  {nome}")
    return 0


def cmd_info(cfg, resto, comandi):
    righe = [(t("l_name"), cfg["nome"]), (t("l_version"), cfg["versione"])]
    if cfg["autore"]:
        righe.append((t("l_author"), cfg["autore"]))
    if cfg["descrizione"]:
        righe.append((t("l_desc"), cfg["descrizione"]))
    righe += [(t("l_command"), NOME_COMANDO), (t("l_lang"), NOME_LINGUA[LINGUA]),
              (t("l_system"), f"{platform.system()} {platform.release()}"),
              ("Python", platform.python_version()),
              (t("l_config"), file_config()), (t("l_plugin"), cartella_plugin())]
    larghezza = max(len(e) for e, _ in righe) + 2
    for etichetta, valore in righe:
        print(f"{etichetta + ':':<{larghezza}}{valore}")
    return 0


def cmd_comandi(cfg, resto, comandi):
    if not comandi:
        print(t("no_cmds"))
        return 0
    print(t("yours"))
    for nome in sorted(comandi):
        print(f"  {nome:<15} -> {comandi[nome]}")
    return 0


def cmd_config(cfg, resto, comandi):
    percorso = file_config()
    if not percorso.exists():
        crea_config_default(percorso)
    print(t("opening", p=percorso))
    apri_in_editor(percorso)
    return 0


def cmd_percorso(cfg, resto, comandi):
    print(file_config())
    return 0


def cmd_aggiungi(cfg, resto, comandi):
    n, c_add = NOME_COMANDO, CMD[LINGUA]["add"]
    if len(resto) < 2:
        print(f"{t('use')}  {n} {c_add} {t('a_add')}")
        print(t("examples"))
        print("  " + t("add_ex1"))
        print(f'  {n} {c_add} {SAMPLE[LINGUA][4][0]} "{PREFISSI[LINGUA][2]}: https://www.google.com/search?q={{q}}"')
        return 1
    nome = resto[0].lower()
    if norm(nome) in RISERVATI or nome.startswith("-"):
        print(t("add_bad", name=nome))
        return 1
    if "=" in nome or " " in nome:
        print(t("add_word"))
        return 1
    try:
        salva_comando(nome, " ".join(resto[1:]))
    except OSError as e:
        print(t("save_err", e=e))
        return 1
    print(t("add_ok", name=nome))
    return 0


def cmd_rimuovi(cfg, resto, comandi):
    if not resto:
        print(f"{t('use')}  {NOME_COMANDO} {CMD[LINGUA]['remove']} {t('a_remove')}")
        return 1
    if togli_comando(resto[0].lower()):
        print(t("removed", name=resto[0]))
        return 0
    print(t("not_exist", name=resto[0]))
    return 1


def _cartella_nel_path(cartella):
    try:
        cartella = Path(cartella).resolve()
        return any(p and Path(p).resolve() == cartella
                   for p in os.environ.get("PATH", "").split(os.pathsep))
    except OSError:
        return False


def cmd_rinomina(cfg, resto, comandi):
    if not resto:
        print(f"{t('use')}  {NOME_COMANDO} {CMD[LINGUA]['rename']} {t('a_rename')}")
        print(t("rn_ex"))
        return 1
    nuovo = resto[0].strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", nuovo):
        print(t("rn_bad"))
        return 1
    if not getattr(sys, "frozen", False):
        print(t("rn_script1"))
        print(t("rn_script2"))
        print(t("rn_script3"))
        return 1
    attuale = APPIMAGE if APPIMAGE else Path(sys.executable).resolve()
    if nuovo.lower() == NOME_COMANDO.lower():
        print(t("rn_same"))
        return 1
    trovato = shutil.which(nuovo)
    if trovato and Path(trovato).resolve() != attuale:
        print(t("rn_prog", name=nuovo))
        return 1
    suffisso = attuale.suffix
    if APPIMAGE and suffisso.lower() == ".appimage" and _cartella_nel_path(attuale.parent):
        suffisso = ""   # in una cartella del PATH il comando si scrive senza ".AppImage"
    destinazione = attuale.with_name(nuovo + suffisso)
    if destinazione.exists():
        print(t("rn_file", name=destinazione.name))
        return 1
    try:
        attuale.rename(destinazione)
    except PermissionError:
        print(t("rn_perm"))
        print(t("rn_admin") if os.name == "nt" else t("rn_sudo", p=attuale, new=nuovo))
        return 1
    except OSError as e:
        print(t("rn_err", e=e))
        return 1
    vecchia = cartella_config()
    nuova = vecchia.with_name(nuovo)
    if vecchia.exists():
        if nuova.exists():
            print(t("rn_cfg_exists", new=nuovo))
        else:
            try:
                vecchia.rename(nuova)
            except OSError:
                print(t("rn_cfg_fail", p=vecchia))
    print(t("rn_done", new=destinazione.name if APPIMAGE else nuovo))
    print(t("rn_done2", old=NOME_COMANDO))
    return 0


def cmd_plugin(cfg, resto, comandi):
    crea_esempi_plugin()
    cartella = cartella_plugin()
    if resto and norm(resto[0]) in PAROLE_APRI:
        cartella.mkdir(parents=True, exist_ok=True)
        print(t("pl_opening", p=cartella))
        apri_predefinito(cartella)
        return 0
    print(t("pl_folder", p=cartella))
    print(t("pl_expl") + "\n")
    plugin = trova_plugin()
    if not plugin:
        print(t("pl_none"))
    for nome, percorso in plugin.items():
        try:
            modulo = carica_plugin(percorso)
            descrizione = next((getattr(modulo, d) for d in DESCRIZIONI_PLUGIN if hasattr(modulo, d)), "")
        except Exception as e:
            descrizione = f"[ERROR: {type(e).__name__}: {e}]"
        print(f"  {nome:<16} {descrizione}")
    print("\n" + t("pl_hint"))
    return 0


def cmd_lingua(cfg, resto, comandi):
    n = NOME_COMANDO
    if not resto:
        print(t("lg_cur", cur=NOME_LINGUA[LINGUA]))
        print(f"\n{t('lg_avail')}")
        for lang in LINGUE:
            print(f"  {NOME_LINGUA[lang]:<12} ({lang})" + ("   *" if lang == LINGUA else ""))
        print(f"\n{t('use')}  {n} {CMD[LINGUA]['language']} {t('a_language')}")
        print(t("lg_ex"))
        return 0
    richiesta = " ".join(resto)
    scelta = ALIAS_LINGUA.get(norm(richiesta))
    if scelta is None:
        print(t("lg_bad", x=richiesta))
        print(t("lg_ex"))
        return 1
    if scelta == LINGUA:
        print(t("lg_same", lang=NOME_LINGUA[scelta]))
        return 0
    try:
        backup = applica_lingua(scelta, cfg, comandi)
    except OSError as e:
        print(t("save_err", e=e))
        return 1
    print(t("lg_done", lang=NOME_LINGUA[LINGUA]))
    if backup:
        print(t("lg_backup", p=backup))
    print(t("lg_note"))
    return 0


def cmd_reset(cfg, resto, comandi):
    risposta = input(t("rs_q") + " ")
    if norm(risposta) in PAROLE_SI:
        crea_config_default(file_config())
        print(t("rs_ok"))
    else:
        print(t("rs_no"))
    return 0


def cmd_shell(cfg, resto, comandi):
    print(t("sh_banner", name=cfg["nome"], ver=cfg["versione"]))
    while True:
        try:
            riga = input(f"{NOME_COMANDO}> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not riga:
            continue
        if norm(riga) in PAROLE_ESCI:
            return 0
        try:
            argv = shlex.split(riga)
        except ValueError:
            argv = riga.split()
        principale(argv)


HANDLER = {"version": cmd_versione, "help": cmd_aiuto, "info": cmd_info,
           "commands": cmd_comandi, "config": cmd_config, "path": cmd_percorso,
           "add": cmd_aggiungi, "remove": cmd_rimuovi, "rename": cmd_rinomina,
           "plugin": cmd_plugin, "language": cmd_lingua, "reset": cmd_reset, "shell": cmd_shell}


# ---------------------------------------------------------------- principale
def esegui_comando_utente(cmd, valore, resto):
    args = " ".join(resto)
    prefisso, _, corpo = valore.partition(":")
    tipo = PREFISSO_ALIAS.get(norm(prefisso))
    if tipo == 0:                                   # esegui / run
        subprocess.run(riempi(corpo.strip(), args), shell=True)
    elif tipo in (1, 2):                            # apri / cerca
        modello = corpo.strip()
        if "{q}" in modello and not args:
            print(t("need_q", cmd=cmd))
            return 1
        apri_predefinito(riempi(modello, args))
    else:
        print(riempi(valore, args))
    return 0


def principale(argv):
    cfg, comandi = carica_config()

    if not argv:
        print(riempi(cfg["saluto"]) if cfg["saluto"] else f"{cfg['nome']} {cfg['versione']}")
        print(t("see_help"))
        return 0

    cmd, resto = argv[0], argv[1:]
    chiave = norm(cmd)

    if chiave in ALIAS_CMD:
        return HANDLER[ALIAS_CMD[chiave]](cfg, resto, comandi)
    utente = {norm(k): k for k in comandi}
    if chiave in utente:
        return esegui_comando_utente(utente[chiave], comandi[utente[chiave]], resto)
    plugin = trova_plugin()
    if chiave in plugin:
        return esegui_plugin(chiave, plugin[chiave], resto)

    print(t("unknown", cmd=cmd))
    nomi = list(utente) + list(plugin) + [CMD[LINGUA][i] for i in CMD[LINGUA]]
    simili = difflib.get_close_matches(chiave, nomi, n=1)
    if simili:
        print(t("maybe", s=simili[0]))
    print(t("see_help"))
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
