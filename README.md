# 🛠️ MYTOOL

> 🇮🇹 **Italiano** | 🇬🇧 [Read in English](README_EN.md)

Un tool da terminale multipiattaforma (**Windows** e **Linux**) semplice, veloce e 100% personalizzabile senza dover programmare.

---

## 🚀 Uso Base

```bash
mytool --version
mytool aiuto
mytool config                       # Apre il file da personalizzare
mytool aggiungi saluto Buongiorno {utente}!
mytool rimuovi saluto
mytool rinomina nuovonome           # Cambia il nome del comando
mytool plugin                       # Gestisce le funzioni in Python
mytool shell                        # Modalità interattiva
```

---

## ⚡ Dare una funzione vera a un comando

Ci sono **3 livelli**, dal più facile al più potente. *(Ordine di priorità: comandi base → comandi del file config → plugin).*

### 1️⃣ Azioni nel file di configurazione (nessuna programmazione)
Apri il file con `mytool config` e scrivi sotto `[comandi]`:

```ini
search = cerca: https://www.google.com/search?q={q}
yt     = cerca: https://www.youtube.com/results?search_query={q}
sito   = apri: https://example.com
blocco = apri: notepad.exe          # Windows
doc    = apri: C:\Users\Mario\Documenti
lista  = esegui: dir                # Windows
lista  = esegui: ls -la             # Linux
```

**Esempi d'uso:**
* `mytool search gatti simpatici` → apre il browser con la ricerca
* `mytool sito` → apre il sito

> **Nota:** `{q}` rappresenta quello che scrivi dopo il comando, già pronto per un indirizzo web.  
> Per creare la stessa riga senza aprire il file (usa le virgolette!):
> ```bash
> mytool aggiungi search "cerca: https://www.google.com/search?q={q}"
> ```

### 2️⃣ Plugin in Python (per chi vuole una funzione vera)
* Scrivi `mytool plugin` per vedere la cartella e gli esempi (`dado`, `trovafile`).
* Un plugin è un file `.py` nella cartella `plugin`: **il nome del file è il nome del comando**.  
  *Esempio:* `saluta.py` → `mytool saluta Mario`

```python
DESCRIZIONE = "Saluta qualcuno"

def esegui(argomenti):          # argomenti = parole scritte dopo il comando
    nome = " ".join(argomenti) or "amico"
    return "Ciao " + nome + "!"
```

* Funzionano i moduli standard di Python più comuni (`random`, `json`, `math`, `re`, `time`, `csv`, `urllib`, `shutil`, `hashlib`...). *Librerie esterne (`pip`) non sono disponibili nell'eseguibile.*
* Se un plugin ha un errore, il programma lo segnala senza bloccarsi.

### 3️⃣ Modificare `mytool.py` e ricostruire l'eseguibile (per programmatori)

---

## ✏️ Rinominare il comando

Dal programma installato:
```bash
mytool rinomina ciao
```
Da quel momento scrivi `ciao --version` (il vecchio nome non funziona più). Viene spostata anche la configurazione, quindi non perdi nulla.
* Vale per il nome nel terminale; il nome mostrato (riga `nome =` nel config) si cambia a parte con `config`.
* **Regole:** nomi solo con lettere, numeri, `-` e `_`.
* **Linux:** se installato in `/usr/local/bin` serve `sudo mytool rinomina ciao`.
* **Disinstallazione:** usa il **nuovo** nome (es. `disinstalla_xxx ciao`).

---

## 📂 Dove sta la configurazione

* **Windows:** `%APPDATA%\NOMECOMANDO\config.txt` *(e cartella `plugin` accanto)*
* **Linux:** `~/.config/NOMECOMANDO/config.txt` *(e cartella `plugin` accanto)*

---

## 📦 Installazione e Compilazione

### 1. Come ottenere l'eseguibile
* **Windows:** `build_windows.bat [nome]` → crea `nome.exe`
* **Linux:** `./build_linux.sh [nome]` → crea `./nome`

*(PyInstaller crea l'eseguibile del sistema su cui gira. In alternativa carica la cartella su GitHub: `.github/workflows/build.yml` li costruisce entrambi, li trovi in **Actions → Artifacts**).*

### 2. Come installarlo
* **Windows:** `installa_windows.bat [nome]` *(con `nome.exe` nella stessa cartella)*
* **Linux:** `./installa_linux.sh [nome]` *(con `./nome` nella stessa cartella)*

Poi riapri il terminale e scrivi:
```bash
nome --version
```

### 3. Rimozione
* **Windows:** `disinstalla_windows.bat [nome]`
* **Linux:** `./disinstalla_linux.sh [nome]`

---

## 📄 Licenza
Distribuito sotto licenza **MIT**. Vedi il file [LICENSE](LICENSE) per maggiori informazioni.
