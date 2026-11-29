# 🛠️ MYTOOL

> 🇮🇹 [Leggi in Italiano](README.md) | 🇬🇧 **English**

A simple, fast, cross-platform (**Windows** and **Linux**) command-line tool that is 100% customizable without needing to write code.

---

## 🚀 Basic Usage

```bash
mytool --version
mytool aiuto                        # Show help
mytool config                       # Open the customization file
mytool aggiungi saluto Hello {utente}!
mytool rimuovi saluto               # Remove a command
mytool rinomina newname             # Rename the main CLI command
mytool plugin                       # Manage Python plugins
mytool shell                        # Interactive mode
```

---

## ⚡ Give a Command Real Functionality

There are **3 levels**, from easiest to most powerful. *(Priority order: built-in commands → config file commands → plugins).*

### 1️⃣ Actions in the Configuration File (No Coding Required)
Open the config file with `mytool config` and write under `[comandi]`:

```ini
search = cerca: https://google.com{q}
yt     = cerca: https://youtube.com{q}
sito   = apri: https://example.com
blocco = apri: notepad.exe          # Windows
doc    = apri: C:\Users\Mario\Documents
lista  = esegui: dir                # Windows
lista  = esegui: ls -la             # Linux
```

**Usage examples:**
* `mytool search cute cats` → opens your browser with the search results
* `mytool sito` → opens the website

> **Note:** `{q}` represents whatever you type after the command, automatically formatted for a web URL.  
> To add the same line directly from the terminal without opening the file (use quotes!):
> ```bash
> mytool aggiungi search "cerca: https://google.com{q}"
> ```

### 2️⃣ Python Plugins (For Real Custom Functions)
* Type `mytool plugin` to see the plugins folder and built-in examples (`dado`, `trovafile`).
* A plugin is a `.py` file inside the `plugin` folder: **the file name becomes the command name**.  
  *Example:* `saluta.py` → `mytool saluta Mario`

```python
DESCRIZIONE = "Greet someone"

def esegui(argomenti):          # argomenti = words typed after the command
    nome = " ".join(argomenti) or "friend"
    return "Hello " + nome + "!"
```

* Most common Python standard library modules work out of the box (`random`, `json`, `math`, `re`, `time`, `csv`, `urllib`, `shutil`, `hashlib`...). *External `pip` libraries are not available inside the compiled executable.*
* If a plugin encounters an error, the tool reports it cleanly without crashing.

### 3️⃣ Edit `mytool.py` and Rebuild the Executable (For Developers)

---

## ✏️ Renaming the Command

From the installed program:
```bash
mytool rinomina hello
```
From that moment on, type `hello --version` (the old name will no longer work). Your configuration folder is automatically moved as well, so you won't lose anything.
* This changes the terminal command name; the displayed name (`nome =` line inside config) can be changed separately via `config`.
* **Rules:** names can only contain letters, numbers, `-`, and `_`.
* **Linux:** if installed in `/usr/local/bin`, run `sudo mytool rinomina hello`.
* **Uninstalling:** use the **new** name (e.g., `disinstalla_xxx hello`).

---

## 📂 Configuration Location

* **Windows:** `%APPDATA%\COMMANDNAME\config.txt` *(with the `plugin` folder right next to it)*
* **Linux:** `~/.config/COMMANDNAME/config.txt` *(with the `plugin` folder right next to it)*

---

## 📦 Building and Installation

### 1. How to Build the Executable
* **Windows:** `build_windows.bat [name]` → creates `name.exe`
* **Linux:** `./build_linux.sh [name]` → creates `./name`

*(PyInstaller builds the executable for the OS it is currently running on. Alternatively, upload the repository to GitHub: `.github/workflows/build.yml` automatically builds both executables, which you can download from **Actions → Artifacts**).*

### 2. How to Install
* **Windows:** `installa_windows.bat [name]` *(with `name.exe` in the same folder)*
* **Linux:** `./installa_linux.sh [name]` *(with `./name` in the same folder)*

Then restart your terminal and type:
```bash
name --version
```

### 3. Uninstalling
* **Windows:** `disinstalla_windows.bat [name]`
* **Linux:** `./disinstalla_linux.sh [name]`

---

## 📄 License
Distributed under the **MIT License**. See the `LICENSE` file for more details.
