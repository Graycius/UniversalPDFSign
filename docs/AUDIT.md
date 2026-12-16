# Audit tecnici — Universal PDF Sign

Autore del progetto: Vito Strano. Raccolta integrale dei dodici audit per versione, dal 0.9.0 al 1.1.3. Le sezioni storiche descrivono lo stato all'epoca e non sostituiscono la guida corrente. I riferimenti a verifiche allora pendenti vanno letti nel loro contesto temporale.

## 0.9.0

### Audit tecnico 0.9.0

#### Riscontri e interventi
| Area | Riscontro | Intervento |
|---|---|---|
| ALTO – batch | durante le finestre modali il batch non era riservato e le operazioni potevano interferire | stato batch separato, pulsanti disattivati e polling sospeso |
| ALTO – PIN | percorso nativo apriva la sessione autenticata prima del nuovo controllo del certificato | verifica pubblica e flag del token prima dell'autenticazione, ripetuta durante la firma |
| ALTO – PDF | collisioni scoperte solo dopo firme precedenti; policy DocMDP 1 non bloccata preventivamente | piano di destinazioni, preflight, verifica dei vincoli e nessuna sovrascrittura |
| MEDIO – IPC | messaggi non validati e timeout con processi figli residui | framing limitato, errori privi di payload, tentativo di terminazione del processo e dei figli |
| MEDIO – registro | nessun limite e controllo dei duplicati | limite, unicità, hash e verifica delle dimensioni |
| MEDIO – rete | messaggio di consenso TSA non esplicito, solo HTTPS | HTTP/HTTPS con consenso e avviso, nessuna eliminazione di HTTP |
| MEDIO – CI | Git LFS falliva per mancanza di oggetti delle release precedenti | checkout LFS, fetch e fsck prima e dopo commit |
| BASSO – UI | annullamento batch e fiducia non conclusiva poco chiari | feedback con conteggi e stato esplicito |
 
#### Perimetro e limiti
Audit statico dei moduli applicativi, broker, driver discovery, anteprima, scroll, configurazione e CI noti; prove automatiche definite nei workflow. Nessuna modifica delle dipendenze richieste e delle funzionalità esistenti. Non si dichiara pentest, certificazione, conformità eIDAS qualificata o test di hardware fisico. I driver autorizzati eseguono codice nativo con i privilegi dell'utente; il processo separato limita crash ma non isola i privilegi. La protezione da manomissione locale non è equivalente a una sandbox o a un sistema di attestation. PIN conservato temporaneamente in memoria Python, non in file o argomenti; non si garantisce azzeramento fisico. HTTP TSA non è cifrato. Validazione offline non conclusiva sulla fiducia. B-T/LT/LTA, ECDSA e middleware reali richiedono test ulteriori; firme remote e CAPI/CNG non implementate. Nessuna autorizzazione proprietaria attestata; audit transitive e GPL da completare. Installer non firmato.

---

## 0.9.1

### Audit tecnico 0.9.1
Non è una certificazione NASA. Revisione statica dei percorsi di discovery, importazione, caricamento, broker, UI e distribuzione.

#### Correzioni
- Nomi fissi e sole installazioni HKLM: aggiunti export PE, HKCU, due viste registro, DisplayIcon, directory standard, ricerca mirata.
- Limiti globali e protezione dai reparse point; diagnostica limiti.
- Registrazione manuale e rifiuto import: nuova scansione immediata.
- Errori DLL e perdita del codice nel bridge x86: categorie distinte senza testo arbitrario/PIN.
- Preload nativo con percorso assoluto e ricerca limitata, nessun fallback al PATH.
- Versione immutabile, setup e ZIP generati dalla stessa directory package, test ZIP e SHA256.

#### Gate
CI: unit test, SoftHSM, firma sequenziale, UI, build Windows, worker x86/x64, test ZIP. Consultare lo stato reale in Actions; non si attesta il superamento prima della conclusione.

#### Rischi residui
Carte fisiche e middleware proprietari non collaudati. Dipendenze non standard possono richiedere riparazione ufficiale. Processo separato non sandbox; hash modulo non attesta ogni dipendenza né impedisce tutte le race locali. DLL con firma non verificata escluse dall'import automatico. Firma Authenticode, revisione licenze e dipendenze, qualifica eIDAS, TSL e CNG/CAPI non certificati. Nessun retry PIN automatico.

---

## 1.0.0

### Audit di consolidamento 1.0.0

Implementato: backend Windows MY CAPI RSA e CNG RSA/ECDSA, autenticazione nativa senza PIN gestito dall'app, controllo del certificato SHA256 e verifica crittografica della firma prima della pubblicazione; discovery PKCS#11 mantenuta. Miglioramenti UI: aggiungi/rimuovi/riordina PDF, selezione singola dei driver, controllo firma e hash per import manuale, profili spiegati, indicatore attività, report e diagnostica esportabili, collegamento alle versioni precedenti.

Gate: test precedenti, firma PDF con certificati temporanei CAPI e CNG su Windows, build x86/x64, integrità Setup/ZIP. Il risultato è attestato esclusivamente da Actions. Il test non prova smart card fisiche, CNG ECDSA hardware, PIN pad, TSA reali o conformità qualificata. Nessun fallback automatico tra provider.

Residui: lista EU TSL autenticata non implementata (non usare liste non verificate); CAdES e firma remota fuori perimetro; aggiornamento automatico e rollback in-place non implementati (installer non firmato); gestione dipendenze in cartelle proprietarie ancora limitata; revisione licenze, test accessibilità Narrator e dispositivi fisici necessari. Non è certificazione NASA/eIDAS.

Ulteriori interventi: limite IPC durante lettura, timeout su discovery e Authenticode, ricerca mirata, backup e ripristino esplicito del registro (solo hash invariati), calcolo hash fuori dal thread grafico, posizioni grafiche predefinite, dettaglio marca temporale/revoca e report. Il render PDF rimane nel thread UI; annullamento immediato di operazioni di firma non previsto per evitare stati incerti. I limiti di ricerca non garantiscono interruzione immediata di una chiamata OS bloccata. La diagnostica può contenere percorsi locali e nomi dei produttori; esaminare prima di condividere.

Gate aggiuntivi: pip-audit per le dipendenze Python su Linux (non equivale a verifica delle DLL o del grafo x86); test con certificati temporanei CAPI RSA, CNG RSA e CNG ECDSA mediante il worker compilato. Stato PIN x86 e messaggi dedicati ove esposti dal token. I risultati restano da verificare in CI.

---

## 1.0.1

### Audit 1.0.1
Interventi: integrazione ETSI pyHanko con LOTL ufficiale, ancore OJEU e pivot autenticati, controllo scadenze nazionale/LOTL, cache atomica, copertura e risultati AdES distinti. Non appiattire i servizi fiduciari in ancore generiche; nessuna qualifica automatica. Test: XML non firmato, scadenze, cache, scope; test di rete reale da verificare separatamente. Le liste possono essere parziali per errori di rete/servizi, il rapporto lo indica. I servizi di revoca richiedono rete autorizzata; non è garanzia eIDAS. Verifica UE distinta dalla firma LT/LTA.
Dipendenze: directory specifica per provider, manifest hash controllato a ogni caricamento, rifiuto omonimie e junction, architettura e quantità limitate; niente PATH globale. Non è sandbox e non attesta dipendenze di sistema o caricamenti interni al middleware. Autorizzazione esplicita, anche per DLL non firmate, resta una decisione dell'utente.
UI: navigazione per attività, scorciatoie e controlli testuali. Smoke test Tk e ispezione UIA Windows. Non è riscrittura su toolkit nativo né certificazione accessibilità; Narrator/NVDA, DPI multipli, hardware reale e test di rete restano da collaudare. Consultare artefatti Actions. Release sperimentale, installer non firmato.

La verifica scadenze usa il payload autenticato estratto dal motore XAdES (API interna della versione 0.38.2, vincolata; test regressione a ogni upgrade). I pivot sono limitati alla directory HTTPS ufficiale; cache scaduta viene ricaricata. Download limitato a 32 MiB dopo decompressione; i puntatori nazionali provengono dalla LOTL autenticata. Il controllo URL non costituisce isolamento di rete completo (risoluzione DNS e revoca demandate allo stack). Il test live IT e ispezione UIA producono artefatti diagnostici; un errore non viene dichiarato come successo. Le DLL aggiuntive devono avere architettura omogenea; registro ripristinato solo se anche le dipendenze autorizzate sono invariate.

---

## 1.0.2

### Audit grafica e usabilità 1.0.2
Riscrittura del layout in ui_shell.py, separata dai controller e dai worker; schermata Home, schede di attività, wizard a tre passi, configurazioni avanzate richiudibili, guida integrata, stato e progressi persistenti. Nessuna autorizzazione automatica di nuovi driver. Le funzioni tecniche 1.0.1 rimangono raggiungibili. I pulsanti Avanti sono condizionati da PDF, certificato e attività in corso. Offline non utilizza rete né ancore manuali; esiti crittografici distinti da qualifica/fiducia. Nessun PIN salvato. Test Tk reali: finestra ridotta, navigazione, wizard, pannelli, blocco busy e verifica offline; test motore precedenti e test UIA. Limiti: toolkit Tk/ttk, tema nativo opzionale, non collaudato con lettori di schermo fisici, high DPI multipli e hardware reale. Nessuna certificazione WCAG/eIDAS. Non sono screenshot reali le eventuali rappresentazioni descrittive.
Layout adattivo: riquadri Home su una o due colonne, gruppi di azioni su più righe, navigazione wizard fissa. Rilevamento High Contrast Windows. Screenshot di CI con dati fittizi, non prova del rendering Windows. Nessun test assistivo umano disponibile.

---

## 1.0.3

### Audit 1.0.3
Correzione PC/SC 0x8010001D/1E, separazione lettore assente e carta assente, traduzione messaggi, ripristino esplicito servizio SCardSvr con UAC e configurazione manuale solo su conferma. Nessuna modifica al PATH o driver. Nessun avvio ripetuto automatico. Controllo esito mediante SCM e PC/SC, nuova scansione; codice HRESULT nella diagnostica. Timer Tk cancellati su chiusura ordinaria. Test mock HRESULT e flusso UI; ripristino amministrativo reale non eseguito in CI, hardware e criteri di dominio richiedono collaudo locale.

---

## 1.0.4

### Audit 1.0.4
Causa del blocco precedente: run 49770068213, build Windows, test_cache KeyError per timestamp file appena scritto. Correzione con time.time_ns e tolleranza limitata; test cache futura oltre 2s rifiutata. Non altera validazione firma XML o scadenza. Audit dei tre disclosure: testo Mostra/Nascondi, pannelli reali, refresh scorrimento, focus al collasso, scorciatoie, test click effettivi a 640x420. Aggiunti riepiloghi e collegamento LT/LTA che apre realmente impostazioni; ripristino profilo standard. Correzione servizio già running ma PC/SC non disponibile. Test amministrativi su PC reale e lettore fisico restano necessari. La pubblicazione è subordinata ai gate CI.

---

## 1.0.5

### Audit 1.0.5
Importazione guidata PKCS#11 senza Authenticode: NotSigned/Unknown/UnknownError consentiti soltanto con consenso individuale e verifica indipendente della provenienza; HashMismatch/NotTrusted e altri stati non ammessi bloccati. Recheck export e architettura, SHA256 e stato/firma prima della registrazione, anche per nomi noti. Stato di autorizzazione salvato, nessuna fiducia eIDAS implicita, worker separato non sandbox. Non viene aggirato WDAC/AppLocker o software di protezione. Scansione generale esclude directory protette non pertinenti senza alterare ACL. Fix teardown del test UI 1.0.4 (doppio destroy); test aggiunti per unsigned, unknown, firma alterata, export mancante e directory escluse. Verifica fisica ATe/CMD e provenienza DLL sul PC non disponibili in CI.

---

## 1.1.0

### Consolidamento 1.1.0
Interventi: orchestrazione scansione con budget, stop fra provider, stati per DLL, scelta esatta conservata, indicazioni UI, collisioni nomi, registro atomico lotto (stato incerto dopo crash, blocco nuovo lotto fino a presa visione), preferenze non sensibili, controllo fiducia TSA, callback UI con test bloccanti. Il registro contiene percorsi locali e hash, non PIN; non attesta la firma di un file di esito incerto e non effettua retry. Non sono implementati: login esplorativo su token con certificati privati, firma remota/CAdES, updater autenticato e rollback binari, protezione completa dipendenze/isolamento, zoom, validazione storica completa e collaudo umano assistivo. Il budget non include sempre la latenza di terminazione processo; nessuna interruzione automatica della firma. Hardware, TSA live, accessibilità e reti istituzionali richiedono verifiche reali. Gate CI obbligatori; non dichiarare pubblicazione prima degli asset.

---

## 1.1.1

### Audit 1.1.1
Zoom reale con viewport, coordinate canvas e limite dimensioni; selezione azzerata al cambio zoom. Autenticazione esplicita per token selezionato, un tentativo, PIN non memorizzato, verifica token e certificato dopo login e prima della firma, supporto x86/x64; nessun tentativo automatico, ultimo tentativo richiede conferma. Windows DLL: lock read/share-read, recheck manifest, ricerca default senza app directory, dipendenze extra esplicite; non è isolamento completo da DLL malevole, loader interno del produttore o TOCTOU su directory non inventariate. Validazione storica AdES LTA con proof-of-existence, timestamp, rapporti distinti e tempo complessivo; non certificazione eIDAS, non archivio storico completo delle TL e non garantita in assenza di evidenze. Test unitari e GUI aggiunti; hardware fisico, smart card con oggetti realmente privati, compatibilità vendor e corpus storico reale da verificare. Installer non firmato. Release prerelease.

---

## 1.1.2

### Audit 1.1.2
Autore Vito Strano; metadati non equivalgono a firma digitale. LZMA2/ultra e ZIP Deflate 9 sono compressione lossless a contenitore; no UPX, no strip o riscrittura PE/DLL/PYD/MSI. Distribuzione compatta: solo OpenSC Light x64 e sorgenti, modalità FullDrivers opt-in preservata; licenze e sorgenti obbligatori conservati. Pulizia della sola directory di staging package, nessun file utente o driver installato rimosso. Eliminati i riferimenti LFS obsoleti del ramo main e le copie delle quattro vecchie procedure di recupero, conservate su IPTM. Test ZIP integrale e rapporto dimensioni con baseline verificata 1.1.1; Windows CI necessaria per misure reali. Hardware fisico, Authenticode del prodotto e test antivirus esterni non attestati. Migrazione dei pacchetti storici indipendente e non completata.

---

## 1.1.3

### Audit 1.1.3
Full middleware profile is the default, with six original MSI files. OpenSC official pinned asset hashes and matching Authenticode publisher; Yubico verified Authenticode publisher and recorded hash. Sources and third-party notices retained. Fail closed if any required package missing or unverifiable. Separate compact build option, not published by normal CI. Package inventory, every ZIP member integrity and size reports. No UPX or modification to vendor binaries. Physical devices, production certification and proprietary redistribution remain outside automatic testing.

---


## 1.1.4

Manutenzione distributiva: la guida locale comprende tutte le immagini, i documenti e il protocollo hardware; la release precedente rimane immutabile. Il collaudo automatico del ramo 1.1.3 aggiornato (run 49786567728) è riuscito. La 1.1.4 richiede una nuova CI prima della pubblicazione. Non viene dichiarato eseguito alcun test con smart card fisiche, né una certificazione eIDAS o Authenticode. I dati di prova devono essere non riservati.
