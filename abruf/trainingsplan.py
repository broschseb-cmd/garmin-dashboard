"""Erstellt den Trainingsplan für die laufende und die drei folgenden Wochen.

Ablauf:
1. Grundumfang aus den Wochen vor dem aktuellen Vier-Wochen-Block bestimmen
2. Umfang je Woche festlegen (drei Wochen Aufbau, eine Woche Entlastung)
3. Umfang auf die Trainingstage verteilen
4. Absolvierte Einheiten zuordnen
5. Harte Einheiten entschärfen, wenn die Erholung heute niedrig ist

Alles beruht auf Daten vor dem jeweiligen Montag. Dadurch bleibt der Plan
innerhalb einer Woche stabil, auch wenn er zweimal täglich neu berechnet wird.
"""

from __future__ import annotations

from datetime import date, timedelta

from .konfiguration import Trainingskonfiguration, Wettkampfziel
from .leistung import leite_trainingstempi_ab

WOCHEN_IM_PLAN = 4
# Drei Wochen Aufbau, dann Entlastung
BLOCK_FAKTOREN = (1.0, 1.05, 1.10, 0.75)
BLOCK_BEZEICHNUNGEN = ("Aufbau 1", "Aufbau 2", "Aufbau 3", "Entlastung")
# Eine Woche darf höchstens so viel mehr bringen als die beste der drei Wochen davor
MAX_WOCHENSTEIGERUNG = 1.10
# Der lange Lauf wächst höchstens um 10 % gegenüber dem längsten der letzten 30 Tage
MAX_STEIGERUNG_LANGER_LAUF = 1.10
RUECKBLICK_LANGER_LAUF_TAGE = 30
# Ein Montag als fester Bezugspunkt, damit die Blöcke über Jahreswechsel weiterlaufen
BEZUGSMONTAG = date(2024, 1, 1)
TAPER_FAKTOREN = {0: 0.5, 1: 0.7}
MAX_TAGE_VERSCHOBEN = 2

RUNDUNG_M = {"laufen": 500, "schwimmen": 100}

# Einheiten je Anzahl Trainingstage; die letzte ist jeweils der lange Lauf
LAUF_ROLLEN = {
    0: [],
    1: ["lang"],
    2: ["qualitaet", "lang"],
    3: ["qualitaet", "locker", "lang"],
    4: ["qualitaet", "locker", "locker", "lang"],
    5: ["locker", "qualitaet", "locker", "locker", "lang"],
}
SCHWIMM_ROLLEN = {
    0: [],
    1: ["ausdauer"],
    2: ["technik", "qualitaet"],
    3: ["technik", "qualitaet", "ausdauer"],
    4: ["technik", "qualitaet", "technik", "ausdauer"],
    5: ["technik", "qualitaet", "technik", "ausdauer", "technik"],
}
# Relativer Anteil am Wochenumfang
ROLLEN_GEWICHTE = {"lang": 1.5, "qualitaet": 1.0, "locker": 1.0, "ausdauer": 1.2, "technik": 0.9}


# ---------------------------------------------------------------- Hilfsfunktionen


def montag_von(tag: date) -> date:
    """Liefert den Montag der Woche, in der der Tag liegt."""
    return tag - timedelta(days=tag.weekday())


def _runde(distanz_m: float, sport: str) -> int:
    """Rundet auf 500 m beim Laufen und 100 m beim Schwimmen."""
    schritt = RUNDUNG_M[sport]
    return max(schritt, round(distanz_m / schritt) * schritt)


def wochenumfang_m(aktivitaeten: list[dict], sport: str, montag: date) -> int:
    """Summiert die Distanz einer Sportart in einer Woche."""
    beginn, ende = montag.isoformat(), (montag + timedelta(days=7)).isoformat()
    return sum(a["distanz_m"] for a in aktivitaeten if a["sport"] == sport and beginn <= a["datum"] < ende)


def _tempo_text(bereich: list[int] | None, einheit: str) -> str | None:
    """Formatiert [330, 365] als "5:30 bis 6:05 min/km"."""
    if not bereich:
        return None
    schnell, langsam = (f"{sekunden // 60}:{sekunden % 60:02d}" for sekunden in bereich)
    return f"{schnell} bis {langsam} min/{einheit}"


# ---------------------------------------------------------------- Schritt 1 und 2: Umfang


def _grundumfang(aktivitaeten: list[dict], sport: str, blockbeginn: date, startumfang_m: float) -> float:
    """Mittelt die drei stärksten der vier Wochen vor dem Block.

    Die schwächste Woche (meist Entlastung oder Urlaub) bleibt außen vor,
    sonst würde der Umfang von Block zu Block schrumpfen.
    """
    wochen = [wochenumfang_m(aktivitaeten, sport, blockbeginn - timedelta(weeks=w)) for w in range(1, 5)]
    staerkste = sorted(wochen, reverse=True)[:3]
    return max(sum(staerkste) / 3, startumfang_m)


def plane_wochenumfaenge(
    aktivitaeten: list[dict], sport: str, erster_montag: date, startumfang_m: float, ziel: Wettkampfziel | None
) -> list[int]:
    """Legt den Umfang der vier Planwochen fest."""
    letzte_wochen = [
        wochenumfang_m(aktivitaeten, sport, erster_montag - timedelta(weeks=w)) for w in range(3, 0, -1)
    ]
    blockposition = (erster_montag - BEZUGSMONTAG).days // 7 % 4
    grundumfang = _grundumfang(aktivitaeten, sport, erster_montag - timedelta(weeks=blockposition), startumfang_m)

    umfaenge: list[int] = []
    for wochennummer in range(WOCHEN_IM_PLAN):
        position = (blockposition + wochennummer) % 4
        if position == 0 and wochennummer > 0:
            # Der nächste Block startet etwas höher als der vorige
            grundumfang *= 1.05
        obergrenze = max(max(letzte_wochen[-3:]) * MAX_WOCHENSTEIGERUNG, startumfang_m)
        umfang = min(grundumfang * BLOCK_FAKTOREN[position], obergrenze)

        if ziel:
            wochen_bis_ziel = (montag_von(ziel.datum) - erster_montag).days // 7 - wochennummer
            umfang *= TAPER_FAKTOREN.get(wochen_bis_ziel, 1.0)

        umfaenge.append(_runde(umfang, sport))
        letzte_wochen.append(umfaenge[-1])
    return umfaenge


# ---------------------------------------------------------------- Schritt 3: Einheiten


def _beschreibe_lauf(rolle: str, distanz_m: int, wochennummer_gesamt: int, tempi: dict) -> dict:
    """Formuliert Titel, Ablauf und Zieltempo eines Laufs."""
    locker = _tempo_text(tempi["laufen_locker"], "km")
    if rolle == "lang":
        return {"titel": "Langer Lauf", "ablauf": "Gleichmäßig und ruhig. Du solltest dich dabei unterhalten können.", "tempo": locker}
    if rolle == "locker":
        return {"titel": "Lockerer Lauf", "ablauf": "Ruhig laufen, zum Schluss 4 Steigerungen über je 80 m.", "tempo": locker}

    # Qualität: Intervalle und Tempodauerlauf im wöchentlichen Wechsel
    hartes_segment_m = distanz_m * 0.45
    if wochennummer_gesamt % 2 == 0:
        wiederholungen = min(8, max(3, round(hartes_segment_m / 800)))
        return {
            "titel": "Intervalle",
            "ablauf": f"Einlaufen, {wiederholungen} × 800 m zügig mit je 400 m Trabpause, auslaufen.",
            "tempo": _tempo_text(tempi["laufen_intervall"], "km"),
        }
    tempo_km = max(2, round(hartes_segment_m / 1000))
    return {
        "titel": "Tempodauerlauf",
        "ablauf": f"Einlaufen, {tempo_km} km kontrolliert zügig, auslaufen.",
        "tempo": _tempo_text(tempi["laufen_tempo"], "km"),
    }


def _beschreibe_schwimmen(rolle: str, distanz_m: int, tempi: dict) -> dict:
    """Formuliert Titel, Ablauf und Zieltempo einer Schwimmeinheit."""
    locker = _tempo_text(tempi["schwimmen_locker"], "100 m")
    # 400 m Ein- und 200 m Ausschwimmen, der Rest ist das Hauptprogramm
    hauptprogramm_m = max(200, distanz_m - 600)
    if rolle == "technik":
        anzahl = max(4, round(hauptprogramm_m / 2 / 50))
        return {
            "titel": "Technik",
            "ablauf": f"400 m einschwimmen, {anzahl} × 50 m Technikübungen, Rest locker in ganzer Lage.",
            "tempo": locker,
        }
    if rolle == "ausdauer":
        anzahl = max(2, round(hauptprogramm_m / 400))
        return {
            "titel": "Ausdauer",
            "ablauf": f"400 m einschwimmen, {anzahl} × 400 m gleichmäßig mit 30 s Pause, 200 m ausschwimmen.",
            "tempo": locker,
        }
    anzahl = max(4, round(hauptprogramm_m / 100))
    return {
        "titel": "Intervalle",
        "ablauf": f"400 m einschwimmen, {anzahl} × 100 m zügig mit 20 s Pause, 200 m ausschwimmen.",
        "tempo": _tempo_text(tempi["schwimmen_intervall"], "100 m"),
    }


def _verteile_umfang(rollen: list[str], umfang_m: int, sport: str, grenze_langer_lauf_m: float | None) -> list[int]:
    """Teilt den Wochenumfang nach Gewicht auf und begrenzt den langen Lauf."""
    summe_gewichte = sum(ROLLEN_GEWICHTE[rolle] for rolle in rollen)
    distanzen = [umfang_m * ROLLEN_GEWICHTE[rolle] / summe_gewichte for rolle in rollen]
    if grenze_langer_lauf_m and "lang" in rollen and len(rollen) > 1:
        position = rollen.index("lang")
        ueberschuss_m = max(0, distanzen[position] - grenze_langer_lauf_m)
        distanzen[position] -= ueberschuss_m
        for i in range(len(rollen)):
            if i != position:
                distanzen[i] += ueberschuss_m / (len(rollen) - 1)
    return [_runde(distanz, sport) for distanz in distanzen]


def _baue_einheiten(
    montag: date, sport: str, tage: list[int], umfang_m: int, tempi: dict, grenze_langer_lauf_m: float | None
) -> list[dict]:
    """Erstellt alle Einheiten einer Sportart für eine Woche."""
    # Mehr als fünf Tage je Sportart plant das Programm bewusst nicht
    tage = tage[:5]
    rollen = (LAUF_ROLLEN if sport == "laufen" else SCHWIMM_ROLLEN)[len(tage)]
    if not rollen:
        return []
    wochennummer_gesamt = (montag - BEZUGSMONTAG).days // 7
    einheiten = []
    for wochentag, rolle, distanz_m in zip(
        tage, rollen, _verteile_umfang(rollen, umfang_m, sport, grenze_langer_lauf_m)
    ):
        beschreibung = (
            _beschreibe_lauf(rolle, distanz_m, wochennummer_gesamt, tempi)
            if sport == "laufen"
            else _beschreibe_schwimmen(rolle, distanz_m, tempi)
        )
        einheiten.append(
            {
                "datum": (montag + timedelta(days=wochentag)).isoformat(),
                "sport": sport,
                "rolle": rolle,
                "distanz_m": distanz_m,
                **beschreibung,
                "status": "geplant",
                "absolviert_m": None,
                "hinweis": None,
            }
        )
    return einheiten


def _setze_wettkampf(einheiten: list[dict], ziel: Wettkampfziel) -> list[dict]:
    """Trägt den Wettkampf ein und entfernt Einheiten am selben Tag und danach."""
    verbleibend = [e for e in einheiten if e["datum"] < ziel.datum.isoformat()]
    wettkampf = {
        "datum": ziel.datum.isoformat(),
        "sport": ziel.sport,
        "rolle": "wettkampf",
        "distanz_m": round(ziel.distanz_m),
        "titel": ziel.name,
        "ablauf": "Wettkampf. Viel Erfolg!",
        "tempo": None,
        "status": "geplant",
        "absolviert_m": None,
        "hinweis": None,
    }
    return [*verbleibend, wettkampf]


# ---------------------------------------------------------------- Schritt 4: Abgleich


def ordne_absolvierte_zu(einheiten: list[dict], aktivitaeten: list[dict], heute: date) -> None:
    """Hakt Einheiten ab: zuerst am selben Tag, dann bis zu zwei Tage verschoben."""
    offene_aktivitaeten = [a for a in aktivitaeten if a["datum"] <= heute.isoformat()]

    for hoechstabstand in range(MAX_TAGE_VERSCHOBEN + 1):
        for einheit in einheiten:
            if einheit["status"] == "erledigt":
                continue
            plantag = date.fromisoformat(einheit["datum"])
            for aktivitaet in offene_aktivitaeten:
                abstand = abs((date.fromisoformat(aktivitaet["datum"]) - plantag).days)
                if aktivitaet["sport"] == einheit["sport"] and abstand == hoechstabstand:
                    einheit["status"] = "erledigt"
                    einheit["absolviert_m"] = aktivitaet["distanz_m"]
                    offene_aktivitaeten.remove(aktivitaet)
                    break

    for einheit in einheiten:
        if einheit["status"] == "geplant" and einheit["datum"] < heute.isoformat():
            einheit["status"] = "ausgelassen"


# ---------------------------------------------------------------- Schritt 5: Erholung


def passe_an_erholung_an(einheiten: list[dict], erholung: dict, heute: date, tempi: dict) -> None:
    """Ersetzt eine harte Einheit von heute durch eine kurze lockere."""
    if erholung["stufe"] != "niedrig":
        return
    for einheit in einheiten:
        ist_hart = einheit["rolle"] in ("qualitaet", "lang")
        if einheit["datum"] != heute.isoformat() or einheit["status"] != "geplant" or not ist_hart:
            continue
        ist_lauf = einheit["sport"] == "laufen"
        einheit["hinweis"] = f"Statt „{einheit['titel']}“, weil deine Erholung heute niedrig ist."
        einheit["titel"] = "Lockerer Lauf" if ist_lauf else "Lockeres Schwimmen"
        einheit["ablauf"] = "Kurz und ruhig. Bei schweren Beinen oder Krankheitsgefühl lieber pausieren."
        einheit["distanz_m"] = _runde(einheit["distanz_m"] * 0.6, einheit["sport"])
        einheit["tempo"] = _tempo_text(
            tempi["laufen_locker" if ist_lauf else "schwimmen_locker"], "km" if ist_lauf else "100 m"
        )


# ---------------------------------------------------------------- Gesamtplan


def erstelle_plan(
    aktivitaeten: list[dict], erholung: dict, konfiguration: Trainingskonfiguration, heute: date
) -> dict:
    """Erstellt den vollständigen Vier-Wochen-Plan samt Tempobereichen."""
    erster_montag = montag_von(heute)
    tempi = leite_trainingstempi_ab(aktivitaeten, stichtag=erster_montag)
    ziel = konfiguration.ziel if konfiguration.ziel and konfiguration.ziel.datum >= erster_montag else None

    lauf_umfaenge = plane_wochenumfaenge(
        aktivitaeten, "laufen", erster_montag, konfiguration.startumfang_laufen_km * 1000, ziel
    )
    schwimm_umfaenge = plane_wochenumfaenge(
        aktivitaeten, "schwimmen", erster_montag, konfiguration.startumfang_schwimmen_m, ziel
    )

    rueckblick = (erster_montag - timedelta(days=RUECKBLICK_LANGER_LAUF_TAGE)).isoformat()
    laengster_lauf_m = max(
        (a["distanz_m"] for a in aktivitaeten
         if a["sport"] == "laufen" and rueckblick <= a["datum"] < erster_montag.isoformat()),
        default=0,
    )

    wochen = []
    for wochennummer in range(WOCHEN_IM_PLAN):
        montag = erster_montag + timedelta(weeks=wochennummer)
        grenze_m = laengster_lauf_m * MAX_STEIGERUNG_LANGER_LAUF or None
        einheiten = [
            *_baue_einheiten(montag, "laufen", konfiguration.lauftage, lauf_umfaenge[wochennummer], tempi, grenze_m),
            *_baue_einheiten(montag, "schwimmen", konfiguration.schwimmtage, schwimm_umfaenge[wochennummer], tempi, None),
        ]
        if ziel and montag_von(ziel.datum) == montag:
            einheiten = _setze_wettkampf(einheiten, ziel)
        einheiten.sort(key=lambda e: e["datum"])

        lange_laeufe = [e["distanz_m"] for e in einheiten if e["rolle"] == "lang"]
        laengster_lauf_m = max([laengster_lauf_m, *lange_laeufe])

        if wochennummer == 0:
            sonntag = (montag + timedelta(days=6)).isoformat()
            diese_woche = [a for a in aktivitaeten if montag.isoformat() <= a["datum"] <= sonntag]
            ordne_absolvierte_zu(einheiten, diese_woche, heute)

        blockposition = (montag - BEZUGSMONTAG).days // 7 % 4
        wochen.append(
            {
                "montag": montag.isoformat(),
                "bezeichnung": BLOCK_BEZEICHNUNGEN[blockposition],
                # Summe der Einheiten, damit Wochenziel und Einzelwerte zusammenpassen
                "laufen_m": sum(e["distanz_m"] for e in einheiten if e["sport"] == "laufen"),
                "schwimmen_m": sum(e["distanz_m"] for e in einheiten if e["sport"] == "schwimmen"),
                "einheiten": einheiten,
            }
        )

    passe_an_erholung_an(wochen[0]["einheiten"], erholung, heute, tempi)
    return {
        "tempi": tempi,
        "ziel": {"name": ziel.name, "datum": ziel.datum.isoformat()} if ziel else None,
        "wochen": wochen,
    }
