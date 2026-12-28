<p align="center">
  <img src="static/logo.svg" width="72" alt="">
</p>

<h1 align="center">NEXUS // CONTROL</h1>

<p align="center">
  <strong>Il tuo iPad diventa il pannello di controllo del PC.</strong><br>
  <code>Windows 11</code> · <code>Python 3.10+</code> · <code>Safari su iPad</code> · <code>HTTPS / TLS 1.2+</code>
</p>

<p align="center">
  <a href="#avvio-rapido">Avvio rapido</a> ·
  <a href="docs/HTTPS.md">Guida HTTPS</a> ·
  <a href="#personalizzazione">Personalizzazione</a> ·
  <a href="#prestazioni-misurate">Prestazioni</a> ·
  <a href="#english">English</a>
</p>

Mentre giochi puoi controllare la temperatura della GPU e regolare il volume senza cambiare finestra sul PC. Nexus gira su Windows e mostra i comandi in Safari sulla tua rete privata.

![Dashboard Nexus con sensori, profili e nove pulsanti touch](docs/dashboard-demo.png)

*Profilo Home a 1024 × 680 pixel. Il computer PC-TEST e le letture dei sensori sono simulati.*

| Profilo | Cosa puoi fare dall’iPad |
| --- | --- |
| 🏠 **Home** | Aprire il browser, scattare uno screenshot o bloccare il PC |
| 🎮 **Gaming** | Avviare giochi, launcher e Discord |
| 💻 **Developer** | Aprire terminale, editor e strumenti di sviluppo |
| 🎧 **Multimedia** | Cambiare brano, mettere in pausa e regolare il volume |

I pulsanti per i programmi che Nexus non trova restano disattivati. Puoi indicare il percorso corretto dall’editor sul PC. La dashboard usa risorse locali. I siti aperti dai pulsanti richiedono la loro connessione.

## Avvio rapido

Servono Windows 11, Python a 64 bit dalla versione 3.10 con pip e venv, OpenSSL per generare i certificati e una rete privata condivisa. Nexus cerca OpenSSL anche nella cartella di Git per Windows. Il PC può essere collegato via Ethernet.

### 1. Installa sul PC

Estrai il progetto e apri PowerShell nella cartella che contiene questa guida. Esegui come utente normale.

```powershell
.\install.bat
```

Lo script scarica le dipendenze da PyPI nella cartella `.venv` e crea `config.json` da [config.example.json](config.example.json) solo se manca. Lascia `host` su `"auto"` se il PC ha una sola interfaccia privata adatta. Altrimenti usa `ipconfig` e indica nel file l’IPv4 della scheda corretta. Mantieni `https` su `true`. Se aggiorni una vecchia configurazione, rimuovi `allowed_ips`.

### 2. Avvia Nexus

```powershell
.\start.bat
```

Al primo avvio Nexus genera i certificati nella cartella `secrets/`. Se la cartella esiste ma mancano la chiave o il certificato del server, consulta la [guida al rinnovo](docs/HTTPS.md#configurazione-e-rinnovo). Lascia aperta la console. Con `Ctrl+C` arresti il server e invalidi la sessione.

### 3. Associa l’iPad

1. Apri in Safari l’indirizzo **HTTPS** mostrato nella console. Per l’uso abituale segui la [guida al profilo attendibile](docs/HTTPS.md#prima-connessione-con-profilo-attendibile).
2. Inserisci sull’iPad il **PIN monouso** della console entro cinque minuti.
3. Digita sul PC il **codice di sei cifre mostrato dall’iPad** e premi Invio entro 60 secondi. Se non riconosci la richiesta, digita `N` e premi Invio.

> [!IMPORTANT]
> **Safari segnala che la connessione non è privata?** Prima di inserire il PIN, segui la [verifica manuale del certificato](docs/HTTPS.md). Per una prova senza profilo devi poter confrontare l’intera impronta SHA-256 del server con quella della console. Se non puoi verificarla o non coincide, fermati.

| Dove | Indirizzo | Funzione |
| --- | --- | --- |
| iPad | URL HTTPS della console, porta predefinita `5050` | Dashboard e comandi |
| PC | [Editor locale](http://127.0.0.1:5051/admin) | Profili, pulsanti, nuovo PIN e revoca |

**Per cambiare iPad**, seleziona **Revoca sessioni** e poi **Nuovo PIN** nell’editor. Chiudere Safari lascia attiva la sessione. Dopo un rifiuto o una scadenza basta un nuovo PIN.

### Uso dalla schermata Home

In Safari scegli **Condividi → Aggiungi alla schermata Home**. Apri l’icona in orizzontale. Safari e la web app possono avere cookie separati. Se hai già associato Safari, revoca la sessione prima di associare la web app.

Il layout è pensato per iPad mini 2 con iOS 12.5.2 a 1024 × 768 o 1024 × 680 pixel CSS. La compatibilità con iOS 9.3.5 è un obiettivo secondario. Quando possibile usa un dispositivo aggiornato.

### Firewall Windows

Nexus non modifica firewall, profilo Windows, router o archivio dei certificati del PC. Se la dashboard era già raggiungibile, HTTPS usa la stessa porta TCP 5050. Il filtro di sottorete è interno a Nexus e non limita gli altri server Python. Le precedenti regole generiche di Python rimangono invariate. Non inoltrare le porte sul router e non esporre l'editor sulla LAN.

## Personalizzazione

Con l'editor puoi creare, ordinare e rimuovere profili e pulsanti, scegliere icone, colori, percorso e argomenti, variare tema, colonne e intervallo. Salva esplicitamente. Il salvataggio sostituisce atomicamente config.json e conserva la versione valida precedente in config.json.bak. Ripristina backup scambia le due versioni. Il backup riguarda i salvataggi dell'editor. Se il server non parte, conserva il file guasto e copia manualmente il backup o l'esempio in config.json.

Il JSON è UTF-8. Il server controlla la data di modifica su richiesta. Con un file non valido mantiene in memoria l'ultima versione valida e segnala il problema nell'editor. Al primo avvio è necessario un file valido. Cambiamenti a host e port richiedono il riavvio. I pulsanti si aggiornano al ciclo successivo. Gli ID sono univoci anche fra profili. Sono ammessi 1–16 profili, fino a 60 pulsanti ciascuno, 1–6 colonne e 2–300 secondi di intervallo. La configurazione predefinita usa 3 colonne e 5 secondi.

Esempio di pulsante da aggiungere a una lista buttons

```json
{
  "id": "editor-personale",
  "name": "Editor",
  "type": "application",
  "path": "C:\\Program Files\\Editor\\Editor.exe",
  "args": ["C:\\Documenti\\note.txt"],
  "icon": "note.svg",
  "color": "#00E5FF",
  "enabled": true
}
```

- **application** accetta un percorso assoluto locale .exe o un nome cercato nel registro e nel PATH. Il campo facoltativo detect abilita i percorsi tipici definiti in modules/commands.py. Rimuovilo quando cambi programma. Usa una stringa per argomento, senza virgolette di shell aggiuntive. Un eseguibile mancante disattiva il comando. Dopo un'installazione salva di nuovo per ripetere la ricerca.
- **url** usa url HTTP o HTTPS nel browser predefinito del PC. Browser apre Google per impostazione iniziale.
- **media** usa action fra play, previous, next, volume_up, volume_down, mute, screenshot e lock. Screenshot invia Stamp e segue le impostazioni di Windows. Il blocco PC è immediato. WSL richiede una distribuzione con il nome indicato in args.
- Copia icone SVG o PNG fidate in static/icons, con nomi semplici senza spazi. Ricarica l'editor. Sono preferibili SVG trasparenti monocromatici con viewBox quadrato, perché la dashboard colora la maschera. Per sostituire un'icona già memorizzata dal browser usa un nuovo nome.

## Prestazioni misurate

Campione di 30 secondi sul processo Nexus in esecuzione su Windows con Python 3.11.1. Il consumo varia con hardware, sensori e intervallo di aggiornamento.

| Metrica | Misura |
| --- | ---: |
| CPU media su tutti i processori logici | 0,013% |
| CPU equivalente su un core | 0,200% |
| RAM residente media | 69,84 MB |
| RAM residente massima | 69,85 MB |

La misura esclude il browser e i programmi avviati. Per ripeterla sul tuo PC segui [Test e benchmark](#test-e-benchmark).

## Architettura

main.py crea due applicazioni Flask servite da Waitress su socket distinti. modules/security.py seleziona la rete e gestisce PIN e sessioni in memoria. modules/admin.py espone l'editor su loopback. modules/configuration.py valida il JSON e aggiorna la cache. modules/commands.py e multimedia.py gestiscono i comandi locali. templates e static contengono HTML, Flexbox, ES5 e XMLHttpRequest senza CDN.

modules/hardware.py usa psutil e una connessione NVML alla prima GPU NVIDIA. Il primo campione CPU e rete richiede un secondo rilevamento per calcolare il delta. La rete misura la scheda selezionata in KiB/s. La memoria è calcolata in unità binarie, etichettate GB nell'interfaccia. Frequenza CPU riportata dal sistema, talvolta nominale. N/D indica dati assenti. La raccolta avviene solo su richiesta autenticata, con cache condivisa. La pagina nascosta sospende il polling. Nessun ciclo nvidia-smi, processo esterno periodico o log applicativo su disco.

### Temperature di CPU, GPU e RAM

La scheda GPU usa il sensore NVIDIA tramite NVML. Per la CPU Nexus legge automaticamente la memoria condivisa di MSI Afterburner se è già aperto e pubblica dati recenti nel formato MAHM v2. Usa la temperatura CPU generale oppure il massimo dei core disponibili. Non avvia programmi esterni. Se abiliti WMI, la lettura CPU di LibreHardwareMonitor ha la precedenza.

La RAM mostra il valore più alto tra i sensori dei moduli riconosciuti tramite LibreHardwareMonitor. Senza sensori compatibili o con WMI disattivato compare N/D. La temperatura della VRAM è esclusa.

Con LibreHardwareMonitor già avviato e il suo provider WMI disponibile, installa il supporto COM con `.venv\Scripts\python.exe -m pip install pywin32` e imposta cpu_wmi a true. Il modulo consulta root\\LibreHardwareMonitor e mostra il massimo dei sensori di temperatura con CPU nell'identificatore. Può differire dalla temperatura package. Se il provider è assente, lento o richiede privilegi, lascia cpu_wmi a false. Non è necessario elevare Nexus.

### Test e benchmark

Dalla radice del progetto

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\layout.py
.\.venv\Scripts\python.exe benchmark.py 12345 --seconds 120
```

Sostituisci 12345 con il PID stampato all'avvio. Misura dopo il riscaldamento, prima senza client e poi con una dashboard visibile, eventualmente durante il gioco. Confronta RAM RSS media e massima con 80 MB e CPU media normalizzata sui processori logici con 0,5%. Il benchmark riporta anche il valore equivalente su singolo core. Esclude browser, applicazioni aperte e processi esterni. Gli obiettivi richiedono misure sul PC.

Il test grafico richiede Chrome nella posizione Windows standard, usa una cartella .check e risposte simulate esclusivamente di test. Le dimensioni della finestra includono la cornice osservata su Windows e vengono verificate tramite innerWidth e innerHeight. Su altre versioni potrebbe essere necessario adeguare la cornice. Verificare separatamente Safari reale, touch, rotazione, stato nascosto e apertura dalla Home.

## Sicurezza e limiti

È ammessa **una sola sessione autenticata** o una richiesta in attesa. Il limite si applica al cookie. Più schede o una copia rubata del cookie possono condividere la sessione. L’approvazione sul PC aggiunge un controllo umano senza garantire due fattori indipendenti.

Conserva in privato `config.json`, i backup e `secrets/`. Per installare il profilo trasferisci solo `Nexus-iPad.cer` tramite un canale fidato. Non condividere schermate della console che mostrano il PIN.

Usa solo una LAN privata fidata. Il server valida sottorete, Host, Origin e token CSRF. PIN monouso di 5 minuti, massimo 5 tentativi globali al minuto. Cookie HttpOnly SameSite Strict valido 24 ore al massimo. **Revoca sessioni** invalida la sessione, la richiesta in attesa e il PIN. Il riavvio elimina le sessioni. Nessun CORS aperto. Il client invia solo ID e versione per le azioni. Mantieni protetti cartella, editor e sessione Windows. Chi controlla il PC locale può configurare eseguibili potenti. Non importare configurazioni non fidate.

**La dashboard accetta solo HTTPS.** Il modulo TLS integrato usa TLS 1.2 o successivo e verifica la sottorete prima di inoltrare HTTP a Waitress su una porta temporanea locale. Il cookie è Secure. Nessun proxy esterno. L'editor rimane separato su HTTP solo su 127.0.0.1. L'indirizzo IP può essere riassegnato e non certifica l'identità di un dispositivo. Il PIN resta obbligatorio per l'associazione. Non esporre il servizio su Internet. Vedi [HTTPS locale](docs/HTTPS.md) e le [indicazioni di sicurezza Flask](https://flask.palletsprojects.com/en/stable/web-security/).

### Risoluzione problemi

- Installazione fallita con errore 10013 o nessuna distribuzione trovata. Verifica accesso a PyPI, versione di Python e restrizioni di rete. Riprova install.bat da PowerShell sul PC.
- Connessione rifiutata. Verifica IP, porta, processo, firewall e isolamento della rete ospiti. Usa l'indirizzo numerico indicato dalla console.
- Errore 403. Controlla indirizzo, origine e PIN. Ricarica la pagina dopo un riavvio. Dopo 429 attendi un minuto.
- GPU N/D. Verifica driver NVIDIA e nvidia-ml-py, quindi riavvia. Singole metriche possono mancare.
- Pulsante inattivo. Imposta il percorso assoluto nell'editor. Un avvio accettato non garantisce il completamento nel programma esterno. Le sessioni bloccate o elevate possono ignorare eventi multimediali.

## Roadmap

- [ ] Verificare rotazione, sospensione e apertura dalla Home su più iPad fisici.
- [ ] Confrontare i consumi a riposo e con la dashboard visibile durante una partita.
- [ ] Estendere il riconoscimento delle applicazioni installate dallo Store.

## English

**Turn an iPad into a touch dashboard for your Windows PC.** Monitor hardware, launch configured apps and control media from Safari on your private network.

1. Install 64-bit Python 3.10 or later on Windows 11. Make sure OpenSSL is available for certificate generation. Run `install.bat` as a regular user.
2. Run `start.bat` and keep the console open. Connect the iPad to the same private subnet and open the HTTPS address shown on the PC.
3. Verify the server certificate before entering the PIN. If Safari warns you, compare the full server SHA-256 fingerprint with the PC console. Stop if you cannot verify it. See the [HTTPS guide in Italian](docs/HTTPS.md).
4. Enter the PC’s one-time PIN on the iPad. Type the six-digit code shown on the iPad into the PC console within 60 seconds and press Enter.

Only one session can be active. To switch devices, open the [local editor](http://127.0.0.1:5051/admin) on the PC and select **Revoca sessioni**, then **Nuovo PIN**. Keep the server on a trusted private network.
