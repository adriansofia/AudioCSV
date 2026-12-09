# AudioCSV

**Sonificazione accessibile di dati numerici CSV tramite altezza del suono e posizione stereo.**

[English version](README.md)

AudioCSV trasforma colonne di numeri in suono: ogni valore diventa un'altezza e
ogni posizione nella serie diventa un punto nello spazio stereo. È pensato per
persone cieche e ipovedenti, che possono esplorare un file CSV in autonomia,
senza programmare, con tastiera, mouse e sintesi vocale.

L'interfaccia vocale è disponibile in italiano e in inglese. Viene scelta
automaticamente dalla lingua del sistema, oppure con `--lang it`.

```bash
pip install "audiocsv[interactive]"
audiocsv --lang it --file dati.csv --colonna valore
```

I file esportati da Excel o LibreOffice in italiano si aprono senza opzioni:
separatore `;`, virgola decimale, separatore delle migliaia (`1.234,5`), codifica
di Excel per Windows e date nel formato giorno/mese/anno vengono riconosciuti.
Quando le date potrebbero essere lette in due modi, il riepilogo vocale dice quale
lettura è stata scelta; `--date-order mdy` o `dmy` la impone.

```bash
audiocsv --lang it --file examples/dati_italiani.csv --colonna vendite
```

Per un export da script, senza domande: `--export file.wav` (se manca `--velocita`
si usa la velocità 3).

Le opzioni italiane della versione 0.1 (`--colonna`, `--velocita`,
`--esporta-wav`, `--senza-voce`, `--no-salva-auto`...) funzionano ancora, e i
file `sonificatore_config.json` della 0.1 vengono riconosciuti e mantengono il
loro suono originale. Con `--preset legacy` si ottiene esattamente il suono
della versione 0.1.

La documentazione completa è in inglese, nella cartella `docs/`.
