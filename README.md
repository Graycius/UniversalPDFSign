# Universal PDF Sign

**Firma e verifica digitalmente i tuoi PDF su Windows, con una procedura guidata.**

Autore e sviluppatore: **Vito Strano** · Versione **1.1.4 Full Edition** · Anteprima tecnica

[Scarica il Setup Windows](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/UniversalPDFSign-1.1.4-Setup.exe) · [Scarica il Portable ZIP](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/UniversalPDFSign-1.1.4-Portable.zip) · [Tutte le versioni](https://github.com/Graycius/UniversalPDFSign/releases)

![Home reale di Universal PDF Sign 1.1.3: pulsanti Inizia a firmare e Verifica un PDF](docs/images/1.1.3/01-home.png)

*Le immagini dell'applicazione sono catture reali della 1.1.3 prodotte da GitHub Actions in ambiente di prova, con dati dimostrativi. L'aspetto su Windows può differire per tema, font e risoluzione. Lo schema del Setup, esplicitamente indicato, è un'illustrazione della procedura e non una fotografia delle finestre di installazione.*

> **Prima di iniziare:** Universal PDF Sign è un'applicazione indipendente, non un gestore che rilascia certificati. Serve un certificato di firma valido e il relativo dispositivo o provider compatibile. L'applicazione e il Setup non sono firmati Authenticode; l'hardware fisico e la conformità eIDAS completa non sono ancora attestati. Provare prima con un documento di esempio e rispettare le regole del proprio ente.

## Indice

- [1. Cosa occorre](#1-cosa-occorre)
- [2. Installazione con Setup, passo per passo](#2-installazione-con-setup-passo-per-passo)
- [3. Versione Portable senza installazione](#3-versione-portable-senza-installazione)
- [4. Configurazione iniziale della smart card](#4-configurazione-iniziale-della-smart-card)
- [5. Come firmare il primo PDF](#5-come-firmare-il-primo-pdf)
- [6. Come verificare una firma](#6-come-verificare-una-firma)
- [7. Risoluzione dei problemi](#7-risoluzione-dei-problemi)
- [8. Aggiornamento, disinstallazione e recupero](#8-aggiornamento-disinstallazione-e-recupero)
- [9. Funzioni avanzate](#9-funzioni-avanzate)
- [10. Sicurezza, collaudo e sviluppo](#10-sicurezza-collaudo-e-sviluppo)

## 1. Cosa occorre

| Necessario | Spiegazione |
| --- | --- |
| PC Windows x64 | Il programma principale è a 64 bit. Comprende un worker separato per i middleware a 32 bit. |
| Un PDF | Per la prima prova usa un documento non riservato. I PDF cifrati non sono supportati. |
| Certificato e dispositivo di firma | Smart card con lettore, token USB oppure certificato nell'archivio personale Windows con provider compatibile. |
| PIN, se richiesto | Il PIN è quello del dispositivo, non la password di Windows. |
| Middleware del produttore | È il software che permette al computer di comunicare con la carta. Può essere già installato. |

Non serve installare Python, un server web, WordPress o un database. Per firma standard PAdES B-B e controllo tecnico offline non è necessaria Internet; per installare driver mancanti, consultare liste europee, revoche o richiedere marche temporali può essere necessaria la rete.

## 2. Installazione con Setup, passo per passo

### Passo 1 — Scarica il programma

Apri la [pagina ufficiale della versione 1.1.4](https://github.com/Graycius/UniversalPDFSign/releases/tag/universal-pdf-sign-v1.1.4). Nella sezione **Assets** scegli **UniversalPDFSign-1.1.4-Setup.exe**.

[Download diretto Setup](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/UniversalPDFSign-1.1.4-Setup.exe) · [File di controllo SHA-256](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/UniversalPDFSign-1.1.4-Setup.exe.sha256)

Non scaricare i file **Source code (zip)** o **Source code (tar.gz)** per installare il programma: sono destinati a chi sviluppa il software.

### Passo 2 — Controlla il download

Il Setup ufficiale è accompagnato dal suo SHA-256. Chi desidera verificarlo può aprire PowerShell nella cartella del download ed eseguire:

```powershell
Get-FileHash .\UniversalPDFSign-1.1.4-Setup.exe -Algorithm SHA256
```

Confronta il valore con il contenuto del file `.sha256` pubblicato nella stessa release. Se i valori non coincidono, non eseguire il file. Il checksum controlla l'integrità rispetto alla release, ma non sostituisce una firma digitale del produttore.

### Passo 3 — Avvia il Setup

1. Apri **Esplora file → Download** e fai doppio clic su `UniversalPDFSign-1.1.4-Setup.exe`.
2. Segui le schermate di installazione in italiano. Quando viene proposta la cartella, puoi lasciare quella predefinita.
3. Prosegui con **Avanti** dove disponibile, poi **Installa**.
4. A installazione conclusa, lascia selezionata **Avvia Universal PDF Sign**, se desideri aprirlo subito, e premi **Fine**.

![Schema illustrativo: download Setup, avvio, scelta destinazione, installazione, apertura del programma](docs/images/setup-flow.svg)

*Schema illustrativo della sequenza; non è uno screenshot del Setup. Le pagine effettivamente mostrate possono dipendere da un'installazione precedente.*

**Se Windows mostra un avviso di sicurezza:** non disattivare SmartScreen, Defender, antivirus o criteri aziendali. Il Setup non ha ancora una firma Authenticode del prodotto. Controlla provenienza, checksum e autorizzazione del tuo amministratore, se necessario.

La cartella predefinita è `%LOCALAPPDATA%\Programs\UniversalPDFSign`. L'installazione principale è per utente corrente e non richiede normalmente privilegi amministrativi. L'installazione del middleware del produttore può invece richiederli.

### Passo 4 — Apri il programma

Dal menu Start cerca **Universal PDF Sign**. La Home ti permette di scegliere **Inizia a firmare** oppure **Verifica un PDF**. Puoi anche fare clic con il tasto destro su un PDF in Esplora file e scegliere **Firma con Universal PDF Sign**; in Windows con menu compatto potresti dover aprire le opzioni aggiuntive.

Se il contatore dei certificati è zero, non è un errore dell'installazione: collega il dispositivo e segui il capitolo 4.

## 3. Versione Portable senza installazione

1. Scarica [UniversalPDFSign-1.1.4-Portable.zip](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/UniversalPDFSign-1.1.4-Portable.zip).
2. Se vuoi controllare l'integrità, confronta il suo SHA-256 con [il checksum pubblicato](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/UniversalPDFSign-1.1.4-Portable.zip.sha256).
3. Fai clic destro sullo ZIP e scegli **Estrai tutto**. Non avviare gli EXE direttamente dall'archivio.
4. Apri la cartella estratta e fai doppio clic su **Avvia.cmd**. Puoi anche avviare `UniversalPDFSign\UniversalPDFSign.exe`.

Conserva tutte le cartelle estratte insieme, soprattutto i due worker. Anche la versione Portable memorizza le proprie preferenze e il registro middleware nel profilo utente Windows: non è una modalità che elimina ogni traccia locale. Il middleware del dispositivo deve comunque essere installato quando necessario.

## 4. Configurazione iniziale della smart card

![Dispositivi e assistenza: rilevamento, ricerca del software e installazione dei pacchetti](docs/images/1.1.3/06-dispositivi.png)

### Se il driver è già installato

1. Collega il lettore USB, inserisci la smart card oppure collega il token.
2. Apri **Dispositivi**.
3. Premi **Rileva certificati**.
4. Se non appare alcun certificato, premi **Cerca middleware**.
5. Seleziona soltanto il driver del tuo dispositivo e autorizzalo dopo aver verificato la sua provenienza.
6. Ripeti **Rileva certificati**.

Il programma può rilevare certificati sia nell'archivio personale Windows (CAPI/CNG) sia tramite PKCS#11. Il nome di un certificato Windows può comparire anche quando la carta non è collegata: il dispositivo viene controllato al momento della firma.

### Se il driver manca: installazione offline

Nella Full Edition 1.1.4 sono inclusi gli installer originali seguenti, con i relativi sorgenti e avvisi di licenza:

| Middleware | 32 bit | 64 bit |
| --- | --- | --- |
| OpenSC 0.27.1 Full | Incluso | Incluso |
| OpenSC 0.27.1 Light | Incluso | Incluso |
| Yubico PIV Tool 2.7.3 | Incluso | Incluso |

1. Apri **Dispositivi → Pacchetti inclusi offline**.
2. Scegli il pacchetto adatto al dispositivo. Se il produttore richiede un middleware specifico, usa quello.
3. Controlla il firmatario, il percorso e il checksum visualizzati; conferma soltanto il pacchetto che intendi installare.
4. Completa l'installer ufficiale del produttore. Se viene richiesto un riavvio, eseguilo.
5. Riapri Universal PDF Sign e scegli **Cerca middleware** o **Rileva certificati**.

Non è necessario installare tutte le varianti Full e Light, né installare contemporaneamente tutti gli MSI. La Full Edition li mette a disposizione, non li installa automaticamente. Consultare il produttore per la scelta dell'architettura.

### Carte ATe/CMD, Aruba, InfoCert, Namirial e altri dispositivi

I middleware proprietari non sono ridistribuiti. Se già presenti possono essere rilevati; in caso contrario usa **Siti ufficiali dei produttori** oppure **Installer locale** con un pacchetto ufficiale firmato già in tuo possesso. Per carte ATe/CMD rispetta le procedure dell'amministratore del sistema e dell'ente.

Se compare **Senza firma digitale** o **Firma non verificabile**, la DLL non è necessariamente inutilizzabile. Universal PDF Sign consente l'autorizzazione individuale dopo il controllo della provenienza, dell'architettura, delle esportazioni PKCS#11 e dello SHA-256. Non autorizzare DLL sconosciute. Una firma alterata o esplicitamente non attendibile viene bloccata.

### Se i certificati sono protetti dal PIN

Dopo la ricerca del token, usa **Accedi ai certificati protetti**. Seleziona il dispositivo corretto, conferma e inserisci il PIN una sola volta, oppure usa il lettore con PIN protetto se disponibile. Questa operazione legge i certificati, non firma documenti. Alla firma verrà richiesta una nuova autenticazione. Il PIN non viene salvato. Se il token segnala PIN bloccato o ultimo tentativo, non procedere alla cieca.

## 5. Come firmare il primo PDF

Per la prima prova utilizza il profilo predefinito **PAdES B-B** (firma digitale PDF standard, senza marca temporale).

### Passo 1 — Scegli il documento

1. Nella Home premi **Inizia a firmare**.
2. Premi **Aggiungi documenti PDF…** e seleziona il file.
3. Controlla l'elenco. Puoi aprire il PDF, rimuoverlo oppure aggiungerne altri.
4. Premi **Avanti: certificato**.

![Firma, primo passaggio: selezione dei documenti](docs/images/1.1.3/02-documenti.png)

### Passo 2 — Scegli chi deve firmare

1. Seleziona il certificato che corrisponde al tuo nominativo e al dispositivo desiderato. Controlla anche scadenza e produttore.
2. Se non trovi il certificato, usa **Rileva certificati**, **Cerca middleware** o **Accedi ai certificati protetti**.
3. Premi **Avanti: conferma**.

![Firma, secondo passaggio: certificato di esempio selezionato](docs/images/1.1.3/03-certificato.png)

*Il nominativo mostrato nell'immagine è fittizio. Non è un certificato realmente utilizzabile.*

### Passo 3 — Controlla le opzioni

Lascia **Mostra la firma sul PDF** selezionato se desideri un riquadro visibile nel documento. Togli la spunta per una firma invisibile. Entrambe sono firme digitali incorporate nel PDF; l'immagine del riquadro non costituisce da sola una firma digitale.

Per una firma standard non serve aprire **Mostra opzioni di firma avanzate +**. Premi **Continua e firma…**.

![Firma, terzo passaggio: riepilogo e conferma](docs/images/1.1.3/04-conferma.png)

### Passo 4 — Indica dove salvare

Scegli una cartella per i PDF firmati e conferma la destinazione. Gli originali rimangono intatti. Il programma genera un nome con suffisso `_firmato.pdf` e, in caso di collisione, cerca un nome alternativo. Non sovrascrive i file già esistenti.

### Passo 5 — Posiziona la firma visibile (se attiva)

Nella finestra **Posizione della firma** seleziona la pagina con **Prima**, **Precedente**, **Successiva**, **Ultima** oppure immetti il numero e premi **Vai**.

![Schema del posizionamento firma: pagina, riquadro e zoom](docs/images/preview-flow.svg)

*Schema illustrativo, non screenshot del selettore.*

Trascina un rettangolo nel punto desiderato oppure usa i pulsanti **In basso a destra**, **In basso a sinistra**, **In alto a destra** o **In alto a sinistra**. Puoi ingrandire la pagina con **Zoom +**, **Zoom −**, **200%**, **400%** e usare le barre di scorrimento. Il cambio di pagina o zoom annulla il riquadro precedente: disegnalo nuovamente. Premi **Conferma posizione**.

### Passo 6 — Conferma e inserisci il PIN

Leggi la finestra **Conferma firma**: documento originale, destinazione, certificato, profilo e posizione. Conferma solo se sono corretti. Inserisci il PIN se richiesto (per CAPI/CNG il provider può mostrare la propria finestra). Non ripetere automaticamente un PIN errato.

Al termine, il programma mostra quanti PDF sono stati salvati e propone di aprire la cartella. Per più documenti la conferma e l'autenticazione possono essere richieste per ogni file. Prima di inviare il documento, esegui il controllo del capitolo successivo.

## 6. Come verificare una firma

![Verifica PDF: modalità europea e storica, offline e manuale](docs/images/1.1.3/05-verifica.png)

1. Apri **Verifica** dalla Home o dalla scheda dedicata.
2. Scegli il tipo di controllo.
3. Premi **Scegli PDF da verificare…**, seleziona il PDF firmato e, se necessario, autorizza la rete.
4. Leggi il riepilogo e il rapporto.
5. Usa **Esporta rapporto** per salvare il risultato in un file di testo.

| Modalità | Quando usarla |
| --- | --- |
| Verifica europea e storica | Quando è disponibile Internet e vuoi consultare liste ufficiali e servizi di revoca. |
| Controllo tecnico offline | Quando non puoi collegarti a Internet; verifica l'integrità crittografica, non attesta necessariamente la fiducia o la revoca. |
| Fiducia manuale | Solo quando conosci e hai importato le ancore di fiducia appropriate. |

**Come leggere il risultato:** integrità e firma crittografica sono distinte dalla fiducia nel certificato, dalla revoca, dalla marca temporale e dalla qualificazione eIDAS. Un esito non conclusivo non equivale automaticamente a una firma falsa o revocata. La data dichiarata dal firmatario non è da sola una prova temporale attendibile. La validazione storica usa le evidenze disponibili, ma non costituisce un rapporto qualificato.

Per aggiornare le liste, apri **Mostra impostazioni di fiducia e liste europee +**, seleziona **IT** (Italia) oppure **ALL** (UE/SEE) e premi **Aggiorna liste UE**. Se il programma segnala liste mancanti o errori, la copertura può essere parziale.

## 7. Risoluzione dei problemi

| Problema | Cosa fare, in ordine |
| --- | --- |
| Zero certificati | Collega carta/lettore, premi **Rileva certificati**, poi **Cerca middleware**. Se necessario installa il driver ufficiale e usa **Accedi ai certificati protetti**. |
| PC/SC 0x8010001D o 0x8010001E | Usa **Ripristina servizio Smart Card** se disponibile. Conferma l'avvio del servizio Windows; su computer gestiti chiedi all'amministratore. |
| Lettore non trovato | Controlla il collegamento USB, il lettore e il driver. Non reinstallare tutto automaticamente. |
| DLL senza firma o firma non verificabile | Verifica che provenga dal produttore ufficiale, poi autorizzala individualmente. |
| Firma DLL alterata o non attendibile | Non autorizzare. Ripristina il middleware ufficiale. |
| Cartella protetta non leggibile | È possibile che Windows protegga quella cartella. Non modificarne permessi o protezioni; cerca il middleware nella sua cartella ufficiale. |
| DLL caricata, ma nessun certificato | Controlla carta e software del produttore; prova l'accesso esplicito ai certificati protetti. |
| PIN errato o bloccato | Interrompi; consulta il gestore del dispositivo. Non tentare PIN a ripetizione. |
| Ricerca lenta | Usa **Ferma ricerca**; l'arresto avviene fra un provider e l'altro. I risultati possono essere parziali. |
| Pulsante Avanti disattivato | Seleziona almeno un PDF o un certificato, a seconda del passaggio. Attendi la conclusione delle operazioni in corso. |
| Non vedi le impostazioni avanzate | Premi **Mostra … +** e scorri verso il basso. **Nascondi … −** le richiude senza cancellare le impostazioni. |
| Firma interrotta o timeout | Apri **Ultimo lotto / recupero esiti**. Verifica gli eventuali PDF presenti prima di autorizzare un nuovo lotto. |
| Rapporto non conclusivo | Leggi le cause nel rapporto; verifica disponibilità delle liste, della rete, delle ancore e delle evidenze temporali. |

Per problemi tecnici apri **Dispositivi → Mostra configurazione tecnica e diagnostica + → Esporta diagnostica**. Prima di condividere il file controlla che non contenga informazioni personali, percorsi riservati o dettagli interni dell'ente. Non inviare PIN, chiavi o documenti riservati.

## 8. Aggiornamento, disinstallazione e recupero

Per aggiornare, chiudi il programma e scarica il nuovo Setup dal [repository ufficiale](https://github.com/Graycius/UniversalPDFSign/releases). Conserva una copia dei documenti originali e firmati e, se opportuno, delle impostazioni in `%LOCALAPPDATA%\UniversalPDFSign`. Non sovrascrivere una versione Portable in uso: estrai quella nuova in una cartella separata. Non è presente un aggiornamento automatico autenticato o un rollback automatico dei binari.

Per disinstallare la versione Setup usa **Impostazioni Windows → App → App installate → Universal PDF Sign → Disinstalla**. I middleware dei produttori sono prodotti separati. La disinstallazione non è una procedura di cancellazione dei documenti; conserva comunque i tuoi backup. Per la Portable chiudi l'applicazione e rimuovi la cartella estratta solo dopo aver salvato i documenti.

La Home dispone di **Ultimo lotto / recupero esiti**. Un file presente con stato incerto non è automaticamente una firma valida: aprilo e verificalo. Solo dopo aver controllato gli esiti usa **Ho controllato gli esiti incerti**; il programma non ritenta automaticamente una firma. Le preferenze, il registro dei middleware e il riepilogo del lotto sono locali al profilo utente, senza PIN persistito.

## 9. Funzioni avanzate

Apri le opzioni avanzate soltanto se servono per un'esigenza precisa.

| Profilo di firma | Descrizione |
| --- | --- |
| B-B | Firma PDF standard senza marca temporale; scelta iniziale. |
| B-T | Firma con marca temporale; serve un servizio TSA attendibile. |
| B-LT | Aggiunge evidenze per la validazione a lungo termine; richiede configurazione appropriata. |
| B-LTA | Estende le evidenze con marche archivistiche; funzionalità sperimentale, da collaudare per il caso d'uso. |

Per un profilo con marca temporale, imposta l'indirizzo TSA previsto dall'ente, importa le ancore PEM/DER appropriate in **Configura fiducia LT/LTA** e autorizza la rete per revoca e validazione manuale. Non usare servizi o certificati di fiducia casuali. Il programma chiede consenso per la richiesta di marca temporale, che invia l'impronta, non il documento. Se non ti serve, scegli **Ripristina firma standard**.

Per una DLL non trovata automaticamente: **Dispositivi → Cerca in una cartella**, oppure nel pannello tecnico **Registra DLL**. Se il produttore usa cartelle aggiuntive, scegli **Aggiungi cartella dipendenze** e autorizza solo le librerie ufficiali. Il registro conserva gli hash; dopo un aggiornamento del driver può essere necessaria una nuova autorizzazione. Non modificare PATH, DLL di sistema o protezioni Windows.

![Guida interna con indicazioni e scorciatoie da tastiera](docs/images/1.1.3/07-guida.png)

La scheda **Guida** include l'opzione tema nativo per l'accessibilità. Puoi usare Tab/Maiusc+Tab, Ctrl+0 (Home), Ctrl+1 (Firma), Ctrl+2 (Verifica), Ctrl+3 (Dispositivi), Ctrl+O (aggiungi PDF), Ctrl+Maiusc+V (verifica), F5 (rileva) e F1 (Guida).

## 10. Sicurezza, collaudo e sviluppo

La firma usa PKCS#11 x86/x64 o CAPI/CNG; la chiave privata rimane nel dispositivo/provider. I worker separati limitano l'impatto di errori nativi, ma non sono una sandbox completa. Le DLL autorizzate e le dipendenze inventariate vengono controllate e bloccate contro modifiche durante l'uso. La verifica UE usa liste autenticate e prove di esistenza per la valutazione storica; la fiducia resta non conclusiva quando mancano evidenze sufficienti.

La 1.1.4 usa compressione lossless LZMA2/ultra per il Setup e ZIP Deflate 9 per il Portable, senza UPX né riscrittura dei binari dei produttori. I pacchetti della release vengono verificati con manifest e checksum. Il [rapporto dimensioni](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/package-size-report.json) e il [manifest dei middleware](https://github.com/Graycius/UniversalPDFSign/releases/download/universal-pdf-sign-v1.1.4/manifest.json) sono pubblici.

**Nota sui pacchetti:** la guida illustrata aggiornata è sempre disponibile su GitHub. La 1.1.4 include anche le immagini e i documenti locali collegati dal README. Le release precedenti rimangono inalterate.

**Collaudo automatico di riferimento:** [GitHub Actions del ramo 1.1.3 aggiornato](https://github.com/Graycius/UniversalPDFSign/actions/runs/49786567728) completato con successo, inclusi test di integrazione SoftHSM, worker x86/x64, CAPI/CNG e verifica ZIP. I controlli online delle liste e UI Automation sono diagnostici e non bloccanti. Non equivalgono a collaudo con carte fisiche, certificazione eIDAS o test umano di accessibilità. La CI della 1.1.4 è consultabile nelle [Actions](https://github.com/Graycius/UniversalPDFSign/actions). Per il collaudo reale usare il [protocollo hardware](docs/COLLAUDO-HARDWARE.md).

[Schermate originali della build (artifact ZIP)](https://github.com/Graycius/UniversalPDFSign/actions/runs/49781163640/artifacts/16991700352) · [Audit](docs/AUDIT.md#114) · [Autore](AUTHORS.md)

<details>
<summary>Compilazione per sviluppatori (non necessaria per usare il programma)</summary>

Servono Windows x64, Python 3.12 x86 e x64, Inno Setup 6 e accesso alle fonti delle dipendenze. In un terminale PowerShell aperto nella cartella del repository, con Python x86 selezionato, eseguire:

```powershell
.\build\Build-Bridge32.ps1
```

Passare poi a Python x64 e compilare la Full Edition:

```powershell
.\build\Build-Windows.ps1 -FullDrivers
python build/package_portable.py --require-full
```

La build completa è predefinita. Il profilo compatto è disponibile con `-FullDrivers:$false`; la pubblicazione ufficiale richiede tutti i sei MSI. I binari generati sono in `dist`; le release non duplicano gli installer nel ramo main.

</details>

## Progetto e riferimenti

**Vito Strano — Universal PDF Sign.** Repository ufficiale: [Graycius/UniversalPDFSign](https://github.com/Graycius/UniversalPDFSign). Per segnalare problemi usa [Issues](https://github.com/Graycius/UniversalPDFSign/issues), evitando dati personali e PIN.

- [Cronologia delle versioni](docs/CHANGELOG.md) · [Raccolta audit tecnici](docs/AUDIT.md)
- [Provenienza e migrazione conclusa](docs/archive/README.md) · [Archivio delle release](https://github.com/Graycius/UniversalPDFSign/releases)
- [OpenSC](https://github.com/OpenSC/OpenSC), [Yubico PIV Tool](https://developers.yubico.com/yubico-piv-tool/), [pyHanko](https://docs.pyhanko.eu/), [PKI Difesa](https://pki.difesa.it/).
- [Licenze e avvisi dei componenti terzi](build/DRIVER-LICENSES.txt). Le attribuzioni e licenze originali dei componenti di terzi restano valide.

