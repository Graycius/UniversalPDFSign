# Audit di consolidamento 1.0.0

Implementato: backend Windows MY CAPI RSA e CNG RSA/ECDSA, autenticazione nativa senza PIN gestito dall'app, controllo del certificato SHA256 e verifica crittografica della firma prima della pubblicazione; discovery PKCS#11 mantenuta. Miglioramenti UI: aggiungi/rimuovi/riordina PDF, selezione singola dei driver, controllo firma e hash per import manuale, profili spiegati, indicatore attività, report e diagnostica esportabili, collegamento alle versioni precedenti.

Gate: test precedenti, firma PDF con certificati temporanei CAPI e CNG su Windows, build x86/x64, integrità Setup/ZIP. Il risultato è attestato esclusivamente da Actions. Il test non prova smart card fisiche, CNG ECDSA hardware, PIN pad, TSA reali o conformità qualificata. Nessun fallback automatico tra provider.

Residui: lista EU TSL autenticata non implementata (non usare liste non verificate); CAdES e firma remota fuori perimetro; aggiornamento automatico e rollback in-place non implementati (installer non firmato); gestione dipendenze in cartelle proprietarie ancora limitata; revisione licenze, test accessibilità Narrator e dispositivi fisici necessari. Non è certificazione NASA/eIDAS.

Ulteriori interventi: limite IPC durante lettura, timeout su discovery e Authenticode, ricerca mirata, backup e ripristino esplicito del registro (solo hash invariati), calcolo hash fuori dal thread grafico, posizioni grafiche predefinite, dettaglio marca temporale/revoca e report. Il render PDF rimane nel thread UI; annullamento immediato di operazioni di firma non previsto per evitare stati incerti. I limiti di ricerca non garantiscono interruzione immediata di una chiamata OS bloccata. La diagnostica può contenere percorsi locali e nomi dei produttori; esaminare prima di condividere.

Gate aggiuntivi: pip-audit per le dipendenze Python su Linux (non equivale a verifica delle DLL o del grafo x86); test con certificati temporanei CAPI RSA, CNG RSA e CNG ECDSA mediante il worker compilato. Stato PIN x86 e messaggi dedicati ove esposti dal token. I risultati restano da verificare in CI.
