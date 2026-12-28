# HTTPS sul tuo iPad

## Prova in Safari senza installare un profilo

1. Avvia `start.bat`. Sulla stessa LAN privata apri in Safari l'URL HTTPS esatto della console. Per questa prova non trasferire file. Se il profilo è già attendibile, puoi usare direttamente la pagina senza rimuoverlo.
2. Se Safari segnala solo una radice sconosciuta, cerca i dettagli del certificato del server. Verifica IP e validità, poi confronta tutte le 32 coppie esadecimali SHA-256 con le due righe **SERVER** sul PC. Ignora solo spazi, separatori e maiuscole. La SHA-256 della **RADICE** è diversa.
3. Prosegui solo se tutto coincide e Safari permette di continuare. Se mancano i dettagli, l'impronta o il comando per continuare, interrompi la prova e usa il profilo descritto sotto. Non inserire mai il PIN in presenza di dubbi. Ripeti il controllo a ogni avviso.
4. Inserisci il PIN della console in Safari, poi digita sul PC il codice mostrato dall'iPad e premi Invio entro 60 secondi. Prima di provare un altro iPad usa **Revoca sessioni** e **Nuovo PIN** nell'editor locale.

Questa verifica manuale vale per la prova corrente. Nexus non può controllare se Safari consente eccezioni o le conserva nella web app Home. Per l'uso abituale è consigliato il profilo.

## Prima connessione con profilo attendibile

1. Collega l'iPad alla stessa sottorete privata del PC. Solo il PC necessita di un indirizzo stabile, indicato nel campo `host` di config.json.
2. Avvia `start.bat` sul PC per generare i certificati se assenti. Apri la cartella `secrets` del progetto. Trasferisci **solo Nexus-iPad.cer** con un canale fidato, ad esempio un trasferimento personale autenticato. Non inviare la cartella, il file server.key o il contenuto della console. Non scaricare il certificato tramite una pagina HTTP non autenticata.
3. Prima di fidarti del certificato controlla la provenienza e confronta l'impronta SHA-256 nei dettagli del certificato con quella ottenuta sul PC con `Get-FileHash .\secrets\Nexus-iPad.cer -Algorithm SHA256`. Se non puoi verificarne la provenienza o l'impronta non corrisponde, fermati.
4. Apri il file sull'iPad. Segui la richiesta di installazione del profilo **Nexus Control Local**. Su iOS 12 controlla anche **Impostazioni → Generali → Profili** o **Profilo scaricato**. Può essere richiesto il codice di sblocco dell'iPad.
5. Vai su **Impostazioni → Generali → Info → Attendibilità certificati** e attiva l'attendibilità completa solo per la radice Nexus verificata. Vedi la [guida Apple](https://support.apple.com/it-it/102390). Il certificato radice è una decisione di fiducia a livello di dispositivo. La chiave di firma temporanea viene eliminata al termine della generazione.
6. In Safari apri l'indirizzo esatto della console, ad esempio `https://192.168.1.123:5050`. Se compare un avviso di sicurezza, non procedere e non inserire il PIN. Verifica ora, data, IP e certificato. Se tutto è regolare, aggiungi alla Home il nuovo URL HTTPS e inserisci il PIN nella web app. Il PIN dura cinque minuti. Dopo averlo inviato, digita nella console il codice mostrato sul tuo iPad e premi Invio entro 60 secondi. Con N e Invio rifiuti. Una richiesta in attesa o una sessione attiva blocca altre associazioni finché non scade o viene revocata con **Revoca sessioni**. Per rigenerarlo usa **Nuovo PIN** nell'editor locale.

## Configurazione e rinnovo

- Per la prima generazione, dalla radice del progetto usa `.\.venv\Scripts\python.exe setup_https.py`. Lo script cerca openssl.exe nella cartella di Git per Windows o nel PATH. Il server usa la libreria ssl di Python e non richiede un processo OpenSSL in background.
- Il certificato del server è valido 365 giorni per l'IP selezionato. Il certificato pubblico della CA dura 730 giorni. La chiave della CA è temporanea e cifrata. Ogni rinnovo genera una nuova radice. Il file server.key resta sul PC, va tenuto privato e non va sincronizzato o condiviso.
- Se cambia solo l'IP dell'iPad nella stessa sottorete, la sessione valida continua a funzionare. Non occorre aggiornare la configurazione, rigenerare il certificato o riavviare Nexus. Gli altri dispositivi della stessa sottorete possono raggiungere la pagina di associazione. Il certificato autentica il PC e la sessione richiede PIN e conferma in console.
- Se cambia l'IP del PC, aggiorna `host` e rinnova il certificato. Anche con host automatico il certificato resta legato all'indirizzo originario. L'indirizzo dell'iPad può cambiare con DHCP e passare a un altro dispositivo, perciò mantieni il PIN segreto.
- Per il rinnovo arresta Nexus, conserva la vecchia cartella in un luogo privato escluso da Git, quindi rigenera i file. Per esempio, da PowerShell esegui `Rename-Item -LiteralPath .\secrets -NewName secrets-old` se la destinazione è libera, poi `.\.venv\Scripts\python.exe setup_https.py`. Rimuovi il vecchio profilo Nexus dall'iPad e ripeti la prima connessione. Rimuovi il profilo anche quando smetti di usare Nexus.
- Se non vedi la pagina controlla che l'URL inizi con https, che non sia una vecchia scorciatoia HTTP e che l'iPad sia nella stessa sottorete del PC. L'editor locale resta su http://127.0.0.1:5051/admin solo sul PC.
- Non è previsto un ripiego automatico su HTTP. Nessuna modifica alle impostazioni di rete o di fiducia di Windows.
