# Collaudo con dispositivi fisici — Universal PDF Sign

Versione di riferimento: 1.1.4 Full Edition. Autore: Vito Strano.

**Stato: da eseguire su dispositivi reali.** Questo protocollo non è un rapporto di collaudo già superato, non attesta la qualificazione eIDAS del software e non sostituisce le procedure dell'ente o del produttore.

## Preparazione

1. Usare un PC Windows x64 autorizzato, un certificato di prova o una smart card consentita e un PDF dimostrativo non riservato. Conservare una copia dell'originale.
2. Installare il Setup ufficiale o estrarre integralmente il Portable. Verificare i checksum della release.
3. Annotare versione Windows, versione applicazione, produttore, modello, versione middleware e architettura. Non annotare PIN, chiavi, identificativi personali o documenti riservati.
4. Scegliere esclusivamente il middleware appropriato. Non installare tutte le varianti in contemporanea. Per ATe/CMD seguire le procedure dell'ente.

## Matrice da compilare

| Prova | Risultato atteso | Esito |
|---|---|---|
| Setup e Portable | Avvio, Home, guida locale con immagini | Non eseguito |
| Lettore scollegato | Nessuna firma; diagnostica comprensibile | Non eseguito |
| Carta collegata | Rilevamento dispositivo e certificato idoneo | Non eseguito |
| PKCS#11 x64 | Riconoscimento e firma B-B | Non eseguito |
| PKCS#11 x86 | Riconoscimento tramite worker separato e firma B-B | Non eseguito |
| CAPI/CNG | Autenticazione del provider e firma verificabile | Non eseguito |
| Certificati privati | Accesso esplicito, poi nuova autenticazione prima della firma | Non eseguito |
| PIN annullato | Nessuna firma pubblicata e nessun nuovo tentativo automatico | Non eseguito |
| Firma invisibile | Firma incorporata, originale intatto | Non eseguito |
| Firma visibile | Riquadro sulla pagina selezionata e verifica positiva dell'integrità | Non eseguito |
| Zoom e scorrimento | Posizionamento coerente anche ingrandendo; selezione da riconfermare | Non eseguito |
| Firma multipla | Esiti separati e nessuna sovrascrittura | Non eseguito |
| Rimozione del dispositivo | Errore gestito senza dichiarare una firma riuscita | Non eseguito |
| Controllo offline | Esito crittografico distinto dalla fiducia | Non eseguito |
| Verifica UE | Rapporti e limiti di copertura espliciti | Non eseguito |
| B-T/LT/LTA | Evidenze temporali controllate con TSA e ancore autorizzate | Non eseguito |
| Riavvio dopo interruzione | Esiti incerti da verificare prima di un nuovo lotto | Non eseguito |
| Uso da tastiera | Focus, lettura controlli e navigazione senza mouse | Non eseguito |

Non provocare PIN errati o blocchi intenzionali su una carta di produzione. Eventuali prove negative di autenticazione richiedono un dispositivo di laboratorio con contatore ripristinabile e autorizzazione del proprietario. La validità del PDF deve essere verificata anche con uno strumento indipendente appropriato al contesto.

## Rapporto di esito

- Data e ambiente:
- Versione software e SHA-256 del pacchetto:
- Modello dispositivo, middleware, architettura:
- Identificativo delle prove e risultato (superato / fallito / non applicabile / non eseguito):
- Rapporto di verifica e diagnostica anonimizzati:
- Anomalie riscontrate:
- Esito finale del collaudatore:

Per le istruzioni d'uso consulta il [README](../README.md). Non allegare PIN, chiavi private o documenti personali alle segnalazioni GitHub.
