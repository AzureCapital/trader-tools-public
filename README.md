# Trader Tools NL: hub en widgets

Vervangt de Engelse hub (`releases/trader-tools-english`) met de Nederlandse tools.

- `academy-tools.js`: de hub. Zelfde werking als de vorige hub (overzicht, werkblad, reviews, vensters),
  met de Nederlandse tool-lijst. Laadt de widgets en `tt-nl.css` vanaf jsDelivr (repo `main`).
- `widgets/*.js`: één zelfstandig script per tool. Rendert in `aztt-<tool>` en gebruikt de sessie van de
  academy voor het journal (`window.AZ_JOURNAL`).
- `tt-nl.css`: gedeelde stijl, elke regel gescoped onder `.aztt-root`, zodat de academy-stijl niet verandert.
- `build_widgets.py`: bouwt widgets en CSS uit `releases/trader-tools-v2/src`. Opnieuw draaien na elke
  wijziging: `python3 releases/trader-tools-nl/build_widgets.py`.

## Wijzigingen ten opzichte van de Engelse hub
- Geen Engelse vertaallaag meer.
- Algo-monitor is verwijderd uit de tool-lijst.
- Tool-ids blijven gelijk (werkblad en reviews zijn daarop gebaseerd).
- Het journal krijgt de academy-sessie; zonder login blijft het lokaal.

## Nog niet gedaan (buiten deze repo)
De academy-HTML verwijst nog naar `academy-tools.js` in de Supabase-bucket `trader-tools/v1.2.1`.
Om over te schakelen moet die verwijzing naar `releases/trader-tools-nl/academy-tools.js` wijzen.

## Release (sinds 2026-12-29)
- De widgets worden op de site geladen vanaf een vaste commit (`TT_VER` in het codeblok Leeromgeving). Een push naar `main` verandert de site dus niet meer vanzelf. Terugdraaien = de vorige commit in `TT_VER` zetten.
- De data (`data/*.json`) komt wel uit `main`, via raw.githubusercontent.com (vijf minuten cache) met jsDelivr als terugval.
- Tests: `python3 -m unittest discover -s tests`.
- `fundamentals.json` heeft `schema: 2`: jaren zijn het jaar waarin het boekjaar eindigt. Oude bestanden zonder `schema` toont de stock grader niet.
