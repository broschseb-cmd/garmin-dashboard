/** Formatiert Zahlen, Zeiten und Daten für die deutsche Anzeige. */

const WOCHENTAGE = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];

/** Zahl mit Komma und Tausenderpunkt; fehlende Werte werden zu einem Strich. */
export function zahl(wert, stellen = 0) {
  if (wert === null || wert === undefined || Number.isNaN(wert)) return "–";
  return wert.toLocaleString("de-DE", { minimumFractionDigits: stellen, maximumFractionDigits: stellen });
}

/** Sekunden als m:ss, zum Beispiel für das Tempo. */
export function tempo(sekunden) {
  if (!sekunden) return "–";
  const gerundet = Math.round(sekunden);
  return `${Math.floor(gerundet / 60)}:${String(gerundet % 60).padStart(2, "0")}`;
}

/** Sekunden als h:mm. */
export function dauer(sekunden) {
  const minuten = Math.round(sekunden / 60);
  return `${Math.floor(minuten / 60)}:${String(minuten % 60).padStart(2, "0")} h`;
}

/** Distanz in der üblichen Einheit der Sportart. */
export function distanz(meter, sport) {
  return sport === "laufen" ? `${zahl(meter / 1000, 1)} km` : `${zahl(meter)} m`;
}

/** Wandelt JJJJ-MM-TT in ein lokales Datum um (new Date(text) würde UTC annehmen). */
export function alsDatum(text) {
  const [jahr, monat, tag] = text.split("-").map(Number);
  return new Date(jahr, monat - 1, tag);
}

/** Wandelt ein lokales Datum zurück in JJJJ-MM-TT. */
export function alsText(datum) {
  const monat = String(datum.getMonth() + 1).padStart(2, "0");
  return `${datum.getFullYear()}-${monat}-${String(datum.getDate()).padStart(2, "0")}`;
}

/** Kurzes Datum: 24.12. */
export function kurzdatum(text) {
  const datum = alsDatum(text);
  return `${datum.getDate()}.${datum.getMonth() + 1}.`;
}

/** Wochentag und Datum: Do 24.12. */
export function tagUndDatum(text) {
  return `${WOCHENTAGE[alsDatum(text).getDay()]} ${kurzdatum(text)}`;
}

/** Nur der Wochentag: Do. */
export function wochentagVon(text) {
  return WOCHENTAGE[alsDatum(text).getDay()];
}

/** Sekunden als 7 h 25 min. */
export function stundenUndMinuten(sekunden) {
  const minuten = Math.round(sekunden / 60);
  return minuten < 60 ? `${minuten} min` : `${Math.floor(minuten / 60)} h ${minuten % 60} min`;
}

/** Minuten seit Mitternacht als 14:30. */
export function uhrzeit(minuten) {
  return `${Math.floor(minuten / 60)}:${String(minuten % 60).padStart(2, "0")}`;
}
