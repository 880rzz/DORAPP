/*
 * Fill only missing display labels in the ISO territory registry from the
 * Unicode Common Locale Data Repository used by Node's built-in ICU:
 * https://github.com/unicode-org/cldr-json/blob/main/cldr-json/cldr-localenames-full/main/hu/territories.json
 * Names are display labels; they do not imply sovereignty, operational
 * presence, or research completion. The existing curated names win.
 *
 * Run with a full-ICU Node runtime (no npm package or network required).
 * To apply an intentional refresh, run with --write and review the diff.
 * Unicode data terms: https://www.unicode.org/license.txt
 */
import { readFileSync, writeFileSync } from "node:fs";

const filename = new URL("../data/global.json", import.meta.url);
const registry = JSON.parse(readFileSync(filename, "utf8"));
if (Intl.DisplayNames.supportedLocalesOf("hu").length !== 1) {
  throw new Error("Hungarian locale data is unavailable; use Node with full ICU.");
}
const display = new Intl.DisplayNames("hu", { type: "region", fallback: "none" });
let inserted = 0;
for (const row of registry.countries) {
  if (!/^[a-z]{2}$/.test(row.iso2)) throw new Error("Invalid two-letter territory ID");
  if (row.name?.hu) continue;
  const label = display.of(row.iso2.toUpperCase());
  if (!label || label === row.iso2.toUpperCase()) {
    throw new Error("Missing Hungarian display label for " + row.iso2);
  }
  row.name = { ...row.name, hu: label };
  inserted++;
}
if (inserted && process.argv.includes("--write")) {
  writeFileSync(filename, JSON.stringify(registry, null, 2) + "\n", "utf8");
} else if (inserted) {
  process.exitCode = 1;
}
console.log("Territories with Hungarian labels:", registry.countries.length,
  "backfill needed/applied:", inserted, "CLDR:", process.versions.cldr);
