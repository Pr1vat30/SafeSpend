# Figure dell'ODD

Diagrammi dei package del capitolo 2 di `2026_C13_ODD`, disegnati come SVG con le stesse regole e la
stessa palette delle figure del RAD e dell'SDD (`src/dd.py` è la copia di `diagrammi_sdd/src/dd.py`).
`src/pk.py` aggiunge il simbolo UML del package (cartella con linguetta) e calcola gli agganci degli archi.
`src/classdiag.py` e `src/common.py` vengono da `diagrammi_rad` (class diagram da un sottoinsieme di PlantUML;
qui il nome del package è a destra); `src/um.py` disegna le classi UML dei pattern, con il ruolo in arancione.

| File | Figura |
|---|---|
| `fig1_package_safespend` | Package SafeSpend (frontend/src e backend/app) |
| `fig2_package_ss1` | Package SS1 – Gestione Autenticazione e Profilo |
| `fig3_package_ss2` | Package SS2 – Gestione Cashflow e Previsioni |
| `fig4_package_ss3` | Package SS3 – Gestione Transazioni e Ricorrenze |
| `fig5_package_ss4` | Package SS4 – Gestione Achievements |
| `fig6_package_ss5` | Package SS5 – Gestione Obiettivi |
| `fig7_package_ss6` | Package SS6 – Gestione Simulazione e Valutazione Rischi |
| `fig8_package_ss7` | Package SS7 – Gestione Assistente Conversazionale |
| `fig9_package_ss8` | Package SS8 – Gestione Accesso al Database |
| `fig10_package_ss9` | Package SS9 – Gestione Dashboard |
| `fig11_cd_modello` | Cap. 4, vista A – modelli ORM e associazioni (da `spec/CD_modello.puml`) |
| `fig12_cd_servizi` | Cap. 4, vista B – servizi per sottosistema e dipendenze (da `spec/CD_servizi.puml`) |
| `fig13_pattern_dao` | Cap. 5 – Data Access Object |
| `fig14_pattern_adapter` | Cap. 5 – Adapter (GeminiAdapter) |
| `fig15_pattern_strategy` | Cap. 5 – Strategy (ForecastEngine) |
| `fig16_pattern_uow` | Cap. 5 – Unit of Work (Scheduler) |
| `fig17_pattern_di` | Cap. 5 – Dependency Injection |

Per rigenerare (servono `python3` e `rsvg-convert`):

```bash
./build.sh                       # tutte le figure
./build.sh fig2_package_ss1      # una sola
```

Le PNG in `png/` sono a 3x. Le inseriscono nel documento
`document/management/tmp/_sorgenti/compila_odd.py` (capitoli 2 e 3) e
`document/management/tmp/_sorgenti/completa_odd_cap45.py` (capitoli 4 e 5).
