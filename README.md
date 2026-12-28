<div align="center">

<img src="EasyCrypt-Mac-PC/icon.png" width="128" alt="Icona di D Crypt">

# D Crypt

**Scrivi messaggi che può leggere solo chi conosce la password della conversazione.**

Su Android, Mac e PC è un’app per cifrare e decifrare testi: stessa cifratura, stessi testi.

</div>

---

## Che cos'è

D Crypt trasforma un testo normale in un testo cifrato da incollare in qualsiasi chat, email o nota, e fa il
percorso inverso per chi conosce la password.

```
Ci vediamo alle 8 🍕   ──►   s/qQG3Bis0JTkkkpYSgROLQGDTxokXYAfj+J2hDAYQKJoAaCT2Ea9p…
```

- **Una password per ogni conversazione**: ogni persona o gruppo ha la sua. Entri nella conversazione, imposti la password e
  cifri o decifri solo con quella.
- **Funziona ovunque**: il testo cifrato è testo semplice, quindi passa per WhatsApp, Telegram, email, note.
- **Tutto in locale**: nessun server, nessun account, nessuna connessione a Internet.
- **Compatibile tra dispositivi**: un testo cifrato sul telefono si decifra sul computer (e nella web app
  EasyCrypt) e viceversa, con la stessa password.

## Le due versioni

| | <img src="EasyCryptKeyboardAndroid/icon/icon-rounded-1024.png" width="40" alt=""><br>**Android** | <img src="EasyCrypt-Mac-PC/icon.png" width="40" alt=""><br>**Mac e PC** |
|---|---|---|
| Cos'è | Editor con la tua tastiera preferita, condivisione e menu di selezione | Finestra per cifrare e decifrare, più scorciatoie globali |
| Cifrare | Scrivi nell’app: il risultato si aggiorna in tempo reale; oppure condividi o selezioni testo | Scrivi o incolli nella finestra, oppure selezioni un testo e premi una scorciatoia |
| Decifrare | Scegli «Decifra» nell’app o nel menu di selezione | Incolli nella finestra, oppure selezioni e premi una scorciatoia |
| Tecnologia | Kotlin, nativa, AndroidX Biometric per il blocco di accesso | Python con tkinter, senza pacchetti obbligatori |
| Cartella | [`EasyCryptKeyboardAndroid/`](EasyCryptKeyboardAndroid/) | [`EasyCrypt-Mac-PC/`](EasyCrypt-Mac-PC/) |
| Guida | [README Android](EasyCryptKeyboardAndroid/README.md) | [README Mac e PC](EasyCrypt-Mac-PC/README.md) |

## Per iniziare

**Android** — scarica l'APK dall'ultima
[release](https://github.com/carellice/easy-crypt/releases/latest), installalo e crea la prima conversazione con la sua password. Puoi usare Gboard o qualsiasi altra tastiera.

**Mac** — scarica `EasyCrypt-Mac-….zip` dall'ultima [release](https://github.com/carellice/easy-crypt/releases/latest), estrailo e apri `EasyCrypt.app`
(al primo avvio: clic destro → «Apri»). In alternativa, dal codice: serve
[Python 3](https://www.python.org/downloads/), poi doppio clic su `EasyCrypt-Mac-PC/EasyCrypt.app`.

**PC** — scarica `EasyCrypt-PC-….exe` dall'ultima
[release](https://github.com/carellice/easy-crypt/releases/latest) e aprilo. In alternativa, con
[Python 3](https://www.python.org/downloads/) installato: scarica `EasyCrypt-PC-….zip`, estrailo e fai doppio
clic su `Avvia EasyCrypt.bat`.

Per ogni conversazione va usata **la stessa password** su tutti i dispositivi e da chi riceve i messaggi: è l'unica cosa che
serve per leggerli. Il nome della conversazione invece resta sul dispositivo e può essere diverso.

Chi aggiorna dalla 1.0.15 o precedente ritrova la password unica di prima nella conversazione **«Generale»**: i messaggi già
cifrati si leggono da lì.

Su Android puoi attivare **Impostazioni › Blocco biometrico** per proteggere l’accesso con impronta, volto o codice di sblocco del telefono, anche quando apri testi da un’altra app.

**Android 1.0.11 usa una nuova chiave di firma:** per passare dalle versioni precedenti devi disinstallare la vecchia app e poi installare il nuovo APK. Prima assicurati di conoscere la password di cifratura: dopo la disinstallazione va reinserita. I messaggi esistenti restano compatibili.

## Come funziona la cifratura

Tutte le versioni usano lo stesso algoritmo, basato su primitive standard:

```
password ──PBKDF2-HMAC-SHA256, 100 000 iterazioni, salt casuale di 16 byte──► chiave AES a 256 bit
testo    ──AES-256-GCM, IV casuale di 12 byte──► testo cifrato + tag di autenticazione (16 byte)

risultato = base64( salt[16] ‖ iv[12] ‖ testo cifrato ‖ tag[16] )
```

- Ogni messaggio ha un IV diverso: lo stesso testo cifrato due volte dà due risultati diversi.
- Il tag di autenticazione rileva una password sbagliata o un testo modificato: in quel caso la decifratura
  fallisce invece di restituire testo senza senso.
- La sicurezza dipende dalla password: usane una lunga e diversa per ogni conversazione (D Crypt rifiuta i doppioni), e comunicala di persona o su un
  canale diverso da quello dei messaggi.

| Implementazione | File |
|---|---|
| Android (Kotlin, `javax.crypto`) | [`EasyCrypt.kt`](EasyCryptKeyboardAndroid/app/src/main/java/com/easycrypt/keyboard/EasyCrypt.kt) |
| Mac e PC (Python) | [`easycrypt_core.py`](EasyCrypt-Mac-PC/easycrypt_core.py) |

Entrambe hanno test automatici che decifrano testi prodotti dalla web app EasyCrypt.

## Struttura

```
EasyCrypt/
├── Pubblica release.command    crea e pubblica i pacchetti di entrambe le versioni
├── EasyCryptKeyboardAndroid/   app Android (progetto Gradle)
└── EasyCrypt-Mac-PC/           programma per Mac e PC (Python)
```

Le due cartelle sono indipendenti: ognuna si compila, si avvia e si può spostare da sola.

## Pubblicare una release

`Pubblica release.command` (doppio clic, su Mac) incrementa la versione, crea i tre pacchetti e li pubblica con
GitHub CLI come release di [`carellice/easy-crypt`](https://github.com/carellice/easy-crypt):

| Pacchetto | Contenuto |
|---|---|
| `EasyCrypt-Android-<versione>.apk` | App Android |
| `EasyCrypt-Mac-<versione>.zip` | `EasyCrypt.app` autonoma, creata con PyInstaller (non richiede Python) |
| `EasyCrypt-PC-<versione>.zip` | Programma in Python con `Avvia EasyCrypt.bat` (richiede Python) |
| `EasyCrypt-PC-<versione>.exe` | Programma autonomo per Windows: lo crea GitHub (`.github/workflows/windows-exe.yml`) qualche minuto dopo la pubblicazione e lo aggiunge alla release |

Servono GitHub CLI autenticata, Android Studio e Python 3 con Tk 8.6+. La versione è unica per tutti i pacchetti
e sta in `EasyCryptKeyboardAndroid/version.properties`; se un passaggio fallisce viene ripristinata e non viene
pubblicato nulla.

La firma Android dalla 1.0.11 richiede la chiave dedicata e il file locale `EasyCryptKeyboardAndroid/keystore.properties` (vedi la guida Android). Per preparare una release da Windows, i workflow `mac-packages.yml` e `windows-exe.yml` possono aggiungere i binari desktop a una release indicando il tag; il workflow Mac produce pacchetti distinti per Apple Silicon e Intel.
