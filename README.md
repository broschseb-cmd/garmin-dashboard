# Garmin-Dashboard für Laufen und Schwimmen

Holt tagsüber alle zehn Minuten Trainingsdaten über Garmins offizielle Personal API, berechnet
daraus einen Vier-Wochen-Plan und veröffentlicht alles als Website auf GitHub Pages.

**Repository und Website sind öffentlich.** Trainingsdaten stehen nie im Repository,
aber auf der Website, einschließlich Startzeiten, Puls, HFV, Ruhepuls und Schlaf.
Strecken erscheinen auf einer Karte von OpenStreetMap. Um Start und Ziel fehlt dabei ein Kreis,
und zwar schon in den veröffentlichten Daten, damit die Wohnadresse nicht erkennbar ist.

## Ablauf

1. Der Taktgeber (`.github/workflows/taktgeber.yml`) startet von 5 bis 22 Uhr etwa alle zehn Minuten, nachts alle zwei Stunden einen schnellen Abruf der letzten sieben Tage. Ab 6:17 und 19:17 Uhr lädt er einmal alles neu. Den Abruf selbst macht `.github/workflows/dashboard-aktualisieren.yml`.
2. `python -m abruf` holt die Daten und schreibt `website/daten/dashboard.json`.
3. GitHub Pages veröffentlicht den Ordner `website/`.

## Einrichtung

1. **Settings > Pages > Source** auf **GitHub Actions** stellen.
2. Garmin-Key als Secret `GARMIN_PERSONAL_API_KEY` anlegen (**Settings > Secrets and variables > Actions**).
   Ohne Key zeigt die Website erfundene Beispieldaten.
3. **Settings > Environments > New environment**: Name `taktgeber`, **Wait timer** auf 9 Minuten.
   Danach unter **Actions > Taktgeber** einmal **Run workflow** drücken. Anhalten: dort **Disable workflow**.

## Angaben ausblenden

In `konfiguration/training.json` auf `false` setzen:

- `gesundheitsdaten_zeigen`: HFV, Ruhepuls und Schlaf
- `orte_zeigen`: Ortsname und Strecke
- `strecken_rand_ausblenden_m`: Mindestabstand der gezeigten Strecke zu Start und Ziel
- `startzeiten_zeigen`: Uhrzeit der Einheiten

## Aufbau

| Ort | Inhalt |
| --- | --- |
| `konfiguration/training.json` | Trainingstage, Startumfang, Ziel, sichtbare Angaben |
| `abruf/garmin_abruf.py` | Anfragen an Garmin |
| `abruf/aufbereitung.py` | Umrechnung in das Format des Dashboards |
| `abruf/strecken.py` | Strecken kürzen, Tempo je Kilometer, Pulszonen |
| `abruf/letzter_stand.py` | Schneller Abruf ergänzt den veröffentlichten Stand |
| `abruf/takt.py` | Zeitplan: welcher Abruf ist fällig? |
| `abruf/feldliste.py` | Zeigt, welche Felder Garmin liefert (nur Namen) |
| `abruf/erholung.py` | Einschätzung aus HFV, Ruhepuls und Schlaf |
| `abruf/leistung.py` | Tempobereiche |
| `abruf/trainingsplan.py` | Vier-Wochen-Plan |
| `abruf/beispieldaten.py` | Erfundene Daten für Vorschau und Tests |
| `website/js/ansichten/` | Eine Datei je Bereich der Website |
| `tests/` | Automatische Tests |

## Trainingsziel eintragen

In `konfiguration/training.json` `"ziel": null` ersetzen:

```json
"ziel": { "name": "Halbmarathon", "datum": "2027-05-09", "sport": "laufen", "distanz_m": 21097 }
```

In den letzten zwei Wochen vor dem Wettkampf sinkt der Umfang automatisch.

## Lokal ausprobieren (Windows, Python ab 3.12)

```powershell
py -m pip install -r requirements.txt pytest
py -m abruf --beispiel
py -m http.server 8000 -d website
py -m pytest
```

Danach <http://localhost:8000> öffnen.

## Grenzen

- Garmin erlaubt den Key nur für private, nicht kommerzielle Nutzung. Er läuft nach spätestens einem Jahr ab.
- Tempobereiche und Erholung sind Schätzungen, keine medizinische Bewertung.
- SWOLF erscheint nur, wenn Garmin den Wert in der Aktivitätsliste mitliefert.
