/** Fasst einzelne Einheiten zu Wochen, Summen und Durchschnitten zusammen. */

import { alsDatum, alsText } from "./format.js";

/** Verschiebt ein Datum (JJJJ-MM-TT) um eine Anzahl Tage. */
export function plusTage(text, tage) {
  const datum = alsDatum(text);
  datum.setDate(datum.getDate() + tage);
  return alsText(datum);
}

/** Montag der Woche, in der das Datum liegt. */
export function montagVon(text) {
  return plusTage(text, -((alsDatum(text).getDay() + 6) % 7));
}

/** Beginn des gewählten Zeitraums: Montag der ersten von n Wochen einschließlich dieser. */
export function zeitraumBeginn(heute, wochen) {
  return plusTage(montagVon(heute), -7 * (wochen - 1));
}

/** Einheiten einer Sportart ab einem Datum, optional vor einem Enddatum. */
export function filtere(aktivitaeten, sport, beginn, ende = "9999") {
  return aktivitaeten.filter((a) => a.sport === sport && a.datum >= beginn && a.datum < ende);
}

export function summe(liste, feld) {
  return liste.reduce((zwischensumme, eintrag) => zwischensumme + (eintrag[feld] ?? 0), 0);
}

/** Durchschnittstempo, nach Distanz gewichtet. */
export function mittleresTempo(aktivitaeten) {
  const distanz = summe(aktivitaeten, "distanz_m");
  return distanz ? aktivitaeten.reduce((s, a) => s + a.tempo_s * a.distanz_m, 0) / distanz : null;
}

/** Durchschnitt aller vorhandenen Werte eines Feldes. */
export function mittelwert(liste, feld) {
  const werte = liste.map((eintrag) => eintrag[feld]).filter((wert) => wert !== null && wert !== undefined);
  return werte.length ? werte.reduce((a, b) => a + b, 0) / werte.length : null;
}

/** Distanz je Woche, auch für Wochen ohne Training. */
export function wochenumfaenge(aktivitaeten, sport, heute, anzahlWochen) {
  const wochen = [];
  for (let montag = zeitraumBeginn(heute, anzahlWochen); montag <= heute; montag = plusTage(montag, 7)) {
    const einheiten = filtere(aktivitaeten, sport, montag, plusTage(montag, 7));
    wochen.push({ datum: montag, distanz_m: summe(einheiten, "distanz_m"), anzahl: einheiten.length });
  }
  return wochen;
}

/** Text zum Vergleich mit dem gleich langen Zeitraum davor. */
export function vergleichMitVorher(jetzt, vorher) {
  if (!vorher) return null;
  const prozent = Math.round((jetzt / vorher - 1) * 100);
  if (prozent === 0) return "wie im Zeitraum davor";
  return `${prozent > 0 ? "+" : "−"}${Math.abs(prozent)} % zum Zeitraum davor`;
}
