# Audit tecnico 0.9.1
Non è una certificazione NASA. Revisione statica dei percorsi di discovery, importazione, caricamento, broker, UI e distribuzione.

## Correzioni
- Nomi fissi e sole installazioni HKLM: aggiunti export PE, HKCU, due viste registro, DisplayIcon, directory standard, ricerca mirata.
- Limiti globali e protezione dai reparse point; diagnostica limiti.
- Registrazione manuale e rifiuto import: nuova scansione immediata.
- Errori DLL e perdita del codice nel bridge x86: categorie distinte senza testo arbitrario/PIN.
- Preload nativo con percorso assoluto e ricerca limitata, nessun fallback al PATH.
- Versione immutabile, setup e ZIP generati dalla stessa directory package, test ZIP e SHA256.

## Gate
CI: unit test, SoftHSM, firma sequenziale, UI, build Windows, worker x86/x64, test ZIP. Consultare lo stato reale in Actions; non si attesta il superamento prima della conclusione.

## Rischi residui
Carte fisiche e middleware proprietari non collaudati. Dipendenze non standard possono richiedere riparazione ufficiale. Processo separato non sandbox; hash modulo non attesta ogni dipendenza né impedisce tutte le race locali. DLL con firma non verificata escluse dall'import automatico. Firma Authenticode, revisione licenze e dipendenze, qualifica eIDAS, TSL e CNG/CAPI non certificati. Nessun retry PIN automatico.
