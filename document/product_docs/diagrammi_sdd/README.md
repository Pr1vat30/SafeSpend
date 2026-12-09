# Figure dell'SDD

Sorgenti delle 7 figure di `docx/2026_C13_SDD.docx`, disegnate come SVG con le regole della skill
diagram-design (connettori ortogonali, etichette su maschera, legenda in basso, un solo accento)
e la palette teal dei diagrammi del RAD.

| File | Figura |
|---|---|
| `fig1_decomposizione` | Figura 1 – Decomposizione in sottosistemi |
| `fig2_architettura` | Figura 2 – Diagramma architetturale |
| `fig3_deployment` | Figura 3 – Hardware/software mapping |
| `fig4_modello_logico` | Figura 4 – CD_SDD, modello logico (crow's foot) |
| `fig5_schema_er` | Figura 5 – Schema ER (Chen) |
| `fig6_function_calling` | Figura 6 – Function Calling (sequenza) |
| `fig7_strategy` | Figura 7 – Strategy Pattern |

Per rigenerare (servono `python3` e `rsvg-convert`):

```bash
./build.sh                 # tutte le figure
./build.sh fig4_modello_logico   # una sola
```

`src/dd.py` contiene palette e primitive comuni; ogni `src/figN_*.py` fissa a mano posizioni e
percorsi. Le PNG in `png/` sono a 3x e sono quelle inserite nel documento Word.
`C13_SDD_v1_backup_prima_dei_diagrammi.docx` è la copia del documento prima della sostituzione.
