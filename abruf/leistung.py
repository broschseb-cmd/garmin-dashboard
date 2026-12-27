"""Schätzt Trainingstempi aus den tatsächlich absolvierten Einheiten."""

from __future__ import annotations

from datetime import date, timedelta

AUSWERTUNGSZEITRAUM_TAGE = 90
# Exponent der Riegel-Formel: Umrechnung einer Laufzeit auf eine andere Distanz
RIEGEL_EXPONENT = 1.06
MINDESTDISTANZ_LAUFEN_M = 3000
MINDESTDISTANZ_SCHWIMMEN_M = 400


def _aktivitaeten_im_zeitraum(aktivitaeten: list[dict], sport: str, stichtag: date, mindestdistanz_m: int) -> list[dict]:
    """Filtert ausreichend lange Einheiten einer Sportart vor dem Stichtag."""
    beginn = (stichtag - timedelta(days=AUSWERTUNGSZEITRAUM_TAGE)).isoformat()
    return [
        a
        for a in aktivitaeten
        if a["sport"] == sport and beginn <= a["datum"] < stichtag.isoformat() and a["distanz_m"] >= mindestdistanz_m
    ]


def schaetze_10km_tempo(aktivitaeten: list[dict], stichtag: date) -> float | None:
    """Rechnet jeden Lauf auf 10 km um und nimmt das beste Ergebnis (Sekunden je km)."""
    laeufe = _aktivitaeten_im_zeitraum(aktivitaeten, "laufen", stichtag, MINDESTDISTANZ_LAUFEN_M)
    # Zeit_10 = Zeit * (10 / Distanz)^1,06; je km gerechnet bleibt der Exponent 0,06
    umgerechnet = [a["tempo_s"] * (10_000 / a["distanz_m"]) ** (RIEGEL_EXPONENT - 1) for a in laeufe]
    return min(umgerechnet) if umgerechnet else None


def schaetze_schwimmtempo(aktivitaeten: list[dict], stichtag: date) -> float | None:
    """Nimmt das schnelle Fünftel der Einheiten als Dauertempo (Sekunden je 100 m)."""
    einheiten = _aktivitaeten_im_zeitraum(aktivitaeten, "schwimmen", stichtag, MINDESTDISTANZ_SCHWIMMEN_M)
    tempi = sorted(a["tempo_s"] for a in einheiten)
    return tempi[len(tempi) // 5] if tempi else None


def leite_trainingstempi_ab(aktivitaeten: list[dict], stichtag: date) -> dict:
    """Leitet Tempobereiche [schnell, langsam] in Sekunden ab. Ohne Daten: None."""
    tempo_10km = schaetze_10km_tempo(aktivitaeten, stichtag)
    schwimmtempo = schaetze_schwimmtempo(aktivitaeten, stichtag)

    def bereich(basis: float | None, schneller: float, langsamer: float) -> list[int] | None:
        return [round(basis + schneller), round(basis + langsamer)] if basis else None

    return {
        "laufen_10km": round(tempo_10km) if tempo_10km else None,
        "laufen_locker": bereich(tempo_10km, 60, 95),
        "laufen_tempo": bereich(tempo_10km, 5, 15),
        "laufen_intervall": bereich(tempo_10km, -20, -8),
        "schwimmen_dauer": round(schwimmtempo) if schwimmtempo else None,
        "schwimmen_locker": bereich(schwimmtempo, 5, 15),
        "schwimmen_intervall": bereich(schwimmtempo, -6, -2),
    }
