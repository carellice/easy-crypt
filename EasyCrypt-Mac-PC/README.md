<div align="center">

<img src="icon.png" width="128" alt="Icona di D Crypt">

# D Crypt per Mac e PC

**Cifra e decifra i tuoi testi dal computer, con una finestra o con una scorciatoia.**

Stessa cifratura di [D Crypt per Android](../EasyCryptKeyboardAndroid/README.md) e della web app
EasyCrypt: ciò che cifri sul telefono lo leggi sul computer, e viceversa.

</div>

---

## Cosa puoi fare

### Nella finestra

1. Dai un nome e una **password** alla conversazione in **«Impostazioni»** (al primo avvio si aprono da sole). Ogni conversazione ha una
   password diversa: tocca il nome in alto per passare a un'altra o crearne una nuova.
2. Scegli **«Cifra»** o **«Decifra»**. Se c'è già un risultato, cambiando modalità diventa il nuovo testo di partenza.
3. Scrivi o incolla il testo: il risultato compare mentre scrivi. Con **«Copia»** lo metti negli appunti.

Se incolli un testo cifrato, D Crypt lo riconosce e passa da solo a «Decifra». Lo sfondo oro indica sempre il testo cifrato, quello chiaro
(o scuro, secondo il tema del sistema) il testo leggibile.

### Da qualsiasi programma, con una scorciatoia

Seleziona un testo in una chat, un'email o un documento e premi la scorciatoia: il testo viene cifrato (o
decifrato) e **sostituito sul posto**. Gli appunti tornano poi com'erano.

| | Mac | PC |
|---|---|---|
| Cifra la selezione | `⌃⌥⌘E` (Control + Opzione + Comando + E) | `Ctrl + Alt + Maiusc + E` |
| Decifra la selezione | `⌃⌥⌘D` | `Ctrl + Alt + Maiusc + D` |

Si cifra con la password della conversazione aperta; per decifrare D Crypt trova da solo la conversazione giusta.

D Crypt deve restare in esecuzione e avere la password inserita. Le scorciatoie funzionano anche con la finestra chiusa e la sola icona in background.

> **Mac, la prima volta**: alla prima scorciatoia si aprono le Impostazioni in *Privacy e sicurezza ›
> Accessibilità*. Attiva D Crypt (il sistema lo richiede per simulare copia e incolla), poi chiudi e riapri
> il programma.

### Icona nel tray o nella barra dei menu

In **«Impostazioni»** puoi premere **«Minimizza nel tray»** su Windows o **«Nascondi nella barra dei menu»** su Mac. Anche chiudendo la finestra con la X (il pulsante rosso su Mac), D Crypt resta attivo: conserva il testo e le password in memoria e continua a gestire le scorciatoie.

- **Windows**: clic sull’icona per riaprire la finestra; clic destro per il menu. Se l’icona è nascosta dal sistema, cercala tra le icone sotto la freccia del tray. Se avvii di nuovo D Crypt (dal desktop o dal menu Start) mentre è già attivo, si riapre la finestra esistente invece di una seconda copia.
- **Mac**: clic sull’icona nella barra dei menu per aprire il menu. Con la finestra nascosta l’app non compare nel Dock.
- **«Apri D Crypt»** riapre la finestra; **«Nascondi finestra»** la richiude; **«Esci»** termina il programma e rimuove l’icona. Puoi uscire anche dal pulsante nella finestra o con `⌘Q` su Mac.

Su Windows la X attende che l’icona nel tray sia pronta, anche subito dopo l’avvio. Se non è possibile creare l’icona, la finestra resta accessibile: la X riprova a creare il tray e **«Esci»** termina il programma. Su Mac, senza icona, la chiusura termina il programma.

### Opzioni

Si trovano in **«Impostazioni»**.

- **Ricorda su questo computer** — vale per le password di tutte le conversazioni, salvate protette dal sistema operativo. Senza la
  spunta restano in memoria solo finché il programma è aperto e all'avvio successivo vanno reinserite.
- **Avvia D Crypt all’accesso al computer** — attiva o disattiva l’avvio automatico al login del tuo utente. Disattivato per impostazione predefinita; la modifica vale dal prossimo accesso. Se sposti l’app, disattiva e riattiva l’opzione dalla nuova posizione.
- **Finestra sempre in primo piano** — comoda per tenerla accanto a una chat.

## Installazione

**Mac, senza installare Python**: scarica `EasyCrypt-Mac-….zip` dall'ultima
[release](https://github.com/carellice/easy-crypt/releases/latest), estrailo e apri `EasyCrypt.app` (al primo avvio: clic destro → «Apri»).

**PC, senza installare Python**: scarica `EasyCrypt-PC-….exe` dalla stessa release e aprilo (se SmartScreen
avvisa: «Ulteriori informazioni» → «Esegui comunque»).

**Dal codice** (Mac e PC): serve [Python 3](https://www.python.org/downloads/) con tkinter (incluso
nell'installer ufficiale). Non ci sono altri pacchetti da installare. Per il PC lo zip `EasyCrypt-PC-….zip`
della release contiene già tutto il necessario.

| | Come si avvia |
|---|---|
| **Mac** | Doppio clic su `EasyCrypt.app`. Si apre come un programma normale e si può trascinare nel Dock |
| **PC** | Doppio clic su `Avvia EasyCrypt.bat` |

Note per il Mac:

- `EasyCrypt.app` deve restare nella stessa cartella di `easycrypt.py`.
- Il Python fornito da Apple (`/usr/bin/python3`) ha una versione di Tk troppo vecchia e viene ignorato: serve
  quello di python.org o di Homebrew.

### App che non richiede Python

Per usare D Crypt su un computer senza Python si può creare un'app autonoma:

| | Script | Risultato |
|---|---|---|
| **Mac** | `Crea app Mac.command` | `dist/EasyCrypt.app` |
| **PC** (da eseguire su Windows) | `Crea app PC.bat` | `dist\EasyCrypt.exe` |

Gli script scaricano PyInstaller in una cartella locale (`.venv-build`). Le app non sono firmate: su un altro
Mac vanno aperte la prima volta con clic destro → «Apri»; su Windows SmartScreen chiede «Ulteriori informazioni»
→ «Esegui comunque».

## Privacy

- Il programma non fa nessuna connessione a Internet.
- Le password salvate stanno nel Portachiavi (Mac) o in file cifrati con DPAPI, leggibili solo dal tuo utente
  (Windows). I nomi delle conversazioni stanno in chiaro in `conversations.json`, nella cartella dati del tuo utente.

---

## Per sviluppatori

### Cifratura

PBKDF2-HMAC-SHA256 (100 000 iterazioni) → AES-256-GCM, output `base64(salt[16] + iv[12] + ciphertext + tag)`.

`easycrypt_core.py` funziona con la sola libreria standard: PBKDF2 viene da `hashlib`, AES-GCM da
un'implementazione in puro Python inclusa nel file. Se è installato il pacchetto `cryptography`, AES-GCM usa
quello. Le due strade producono testi intercambiabili e sono entrambe coperte dai test.

```bash
python3 test_easycrypt.py
python3 -m unittest test_startup.py test_tray.py test_conversations.py
```

### Struttura

| File | Ruolo |
|---|---|
| `easycrypt.py` | Finestra (tkinter) e flusso delle scorciatoie |
| `ui.py` | Colori, tema chiaro e scuro, forme a D e controlli disegnati senza pacchetti aggiuntivi |
| `easycrypt_core.py` | Algoritmo di cifratura |
| `hotkeys.py` | Scorciatoie globali e tasti simulati via `ctypes` (Carbon e CoreGraphics su Mac, `user32` su Windows) |
| `tray.py` | Icone e menu nativi via `ctypes`: NSStatusBar su Mac, Shell_NotifyIcon su Windows; callback inoltrati al thread Tk |
| `test_tray.py` | Test di chiusura, riapertura, uscita, ripristino dopo errori e API Win32 simulate |
| `startup.py` | Avvio al login tramite LaunchAgent su Mac o chiave Run del proprio utente su Windows |
| `password_store.py` | Elenco delle conversazioni e password nel Portachiavi (comando `security`) o con DPAPI |
| `test_conversations.py` | Test delle conversazioni: password separate, passaggio dalla vecchia password unica, eliminazione |
| `EasyCrypt.app` | Lanciatore per Mac: avvia `easycrypt.py` senza Terminale |
| `Avvia EasyCrypt.bat` | Lanciatore per Windows |
| `Crea app Mac.command`, `Crea app PC.bat` | Creazione dell'app autonoma con PyInstaller |
| `test_easycrypt.py` | Test di compatibilità con i testi cifrati dalla web app |
| `icon.png`, `icon.icns`, `icon.ico` | Icone |

### Come funziona la scorciatoia

1. Attende il rilascio dei tasti della scorciatoia.
2. Salva gli appunti, li svuota e simula «copia».
3. Cifra o decifra il testo copiato, lo mette negli appunti e simula «incolla».
4. Ripristina gli appunti di prima.

Su Mac gli appunti vengono letti e scritti con `pbpaste`/`pbcopy`: tkinter, quando la finestra è in secondo
piano, non vede ciò che copiano gli altri programmi.

### Stato delle verifiche

- **Mac**: finestra, cifratura, Portachiavi e registrazione delle scorciatoie provati; il flusso della
  scorciatoia è provato con copia e incolla simulati.
- **Windows**: il codice specifico (scorciatoie, DPAPI, script `.bat`) non è ancora stato provato su un PC.
