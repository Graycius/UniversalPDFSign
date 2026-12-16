# Migrazione da IPTM

Sorgenti operativi 1.1.1 importati nel ramo `main` dal commit [e983fd1](https://github.com/Graycius/IPTM/commit/e983fd15dac2f99db9825f6782eb48aaf51e1d07). Il link alle release nell'applicazione è stato aggiornato; le procedure Windows sono state adattate al ramo main. I vecchi workflow di recupero sono archiviati in docs/archive/workflows, non attivi. Le release storiche rimangono disponibili nell'origine.

La cronologia originale ha antenati IPTM. Il workflow di migrazione riparte dal primo commit Universal PDF Sign `b76a7e7ad31e4f043020e67f98f112646b921c55` e ricostruisce solo i commit di questo progetto: gli SHA risultanti differiscono perché cambia la parentela, mentre i contenuti e le date dei commit sono mantenuti; i vecchi workflow sono spostati in docs/archive/workflows per conservarli come documentazione non eseguibile. I tag sono ricreati sui commit corrispondenti. Non si trasferisce il firewall. La tabella di corrispondenza viene pubblicata come artifact del workflow. I binari e Git LFS vengono trasferiti separatamente e verificati. Non vengono cancellati tag, file o release di IPTM.

**Stato:** sorgenti copiati; cronologia e asset storici da confermare tramite GitHub Actions. Date originali delle release preservate nelle note, non come nuove date GitHub. I log CI originali restano nel repository storico. Il workflow di migrazione non deve essere riutilizzato per aggiornamenti futuri.

| Versione | Data originale | Asset | Archivio storico |
|---|---|---:|---|
| v1.1.1 | 2026-12-16T10:37:23Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v1.1.1) |
| v1.1.0 | 2026-12-16T10:29:46Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v1.1.0) |
| v1.0.5 | 2026-12-16T10:21:04Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v1.0.5) |
| v1.0.2 | 2026-12-16T09:48:51Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v1.0.2) |
| v1.0.1 | 2026-12-16T09:37:38Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v1.0.1) |
| v1.0.0 | 2026-12-16T09:27:51Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v1.0.0) |
| v0.9.1 | 2026-12-16T09:10:31Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.9.1) |
| v0.9.0 | 2026-12-11T13:19:10Z | 6 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.9.0) |
| v0.8.0 | 2026-12-11T13:01:32Z | 3 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.8.0) |
| v0.7.0 | 2026-12-11T12:26:39Z | 3 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.7.0) |
| v0.6.0 | 2026-12-11T12:07:43Z | 3 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.6.0) |
| v0.4.0 | 2026-12-11T11:50:59Z | 3 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.4.0) |
| v0.3.0 | 2026-12-11T11:46:46Z | 2 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.3.0) |
| v0.2.0 | 2026-12-11T11:34:13Z | 2 | [Release originale](https://github.com/Graycius/IPTM/releases/tag/universal-pdf-sign-v0.2.0) |

[Collaudo originale 1.1.1](https://github.com/Graycius/IPTM/actions/runs/49776043792)

## Pulizia della sede originale
La rimozione di ramo, tag e release IPTM è autorizzata solo dopo la pubblicazione e verifica byte per byte dell'intero archivio nel repository dedicato. Il certificato tecnico di migrazione (manifest SHA-256, mappa commit/tag e ID release) sarà `docs/archive/migration-verified.json`. La procedura non riscrive il ramo principale IPTM né elimina altri progetti. I riferimenti storici alle release di origine possono cessare di funzionare dopo la pulizia; consultare le [release del repository dedicato](https://github.com/Graycius/UniversalPDFSign/releases).
