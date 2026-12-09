# Figure del RAD

Le 26 figure UML di `docx/2026_C13_RAD.docx` (esclusi i mock-up), nello stesso stile delle figure dell'SDD
(`../diagrammi_sdd`, palette teal, connettori ortogonali, etichette su maschera).

| Cartella | Contenuto |
|---|---|
| `spec/` | sorgenti PlantUML (copiati da `tmp_docs/uml` e corretti; i file `AD_UC_RF_CF_1`, `AD_UC_RF_PRE_2` e `SD_UC_RF_PRE_2` sono trascritti dalle figure disegnate a mano) |
| `src/seqdiag.py` | sequence diagram, letti direttamente da `spec/SD_*.puml` |
| `src/actdiag.py` | activity diagram con swimlane, letti da `spec/AD_*.puml` |
| `src/classdiag.py` | class diagram su griglia, con layout in `src/fig_CD_*.py` |
| `src/fig_SCD_*.py`, `src/fig_UCD_*.py` | statechart e use case diagram |
| `svg/`, `png/` | risultati; le PNG (2,5x) sono quelle inserite nel documento |

`CD_SafeSpend` è diviso in due pannelli (modello delle entità; package con dipendenze);
la versione con tutte le relazioni è `CD_SafeSpend_completo`.

Per rigenerare (servono `python3` e `rsvg-convert`):

```bash
./build.sh                  # tutte le figure
./build.sh SD_UC_RF_CF_1    # una sola
```

`C13_RAD_v1_backup_prima_dei_diagrammi.docx` è la copia del documento prima della sostituzione.
