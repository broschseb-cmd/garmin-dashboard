/** Verlauf eines Tages in Zehn-Minuten-Schritten, für Gesundheit und Tagesansicht. */

import { liniendiagramm } from "../diagramme.js";
import { uhrzeit, zahl } from "../format.js";

const ARTEN = {
  puls: { titel: "Puls im Tagesverlauf", untertitel: "Mittel über zehn Minuten", farbe: "var(--laufen)" },
  energie: { titel: "Body Battery", untertitel: "0 ist leer, 100 ist voll", farbe: "var(--koerper)" },
};

/** werte: [[Minute seit Mitternacht, Wert], …] */
export function verlaufsdiagramm(art, werte) {
  return liniendiagramm({
    ...ARTEN[art], spaltentitel: ARTEN[art].titel, zeittitel: "Uhrzeit",
    punkte: werte.map(([minute, wert]) => ({ minute, wert })),
    format: (wert) => zahl(wert), zeitwert: (p) => p.minute, zeitformat: (p) => uhrzeit(p.minute),
  });
}
