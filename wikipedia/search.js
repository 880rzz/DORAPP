(() => {
  const box = document.querySelector(".wiki-filters");
  if (!box) return;
  const query = document.getElementById("wikiQuery");
  const kind = document.getElementById("wikiKind");
  const country = document.getElementById("wikiCountry");
  const count = document.getElementById("wikiCount");
  const empty = document.getElementById("wikiEmpty");
  const entries = Array.from(document.querySelectorAll(".wiki-results [data-kind]"));
  const normalize = value => String(value).normalize("NFKD").replace(/\p{M}/gu, "").toLocaleLowerCase("hu").trim();
  function filter() {
    const tokens = normalize(query.value).split(/\s+/).filter(Boolean);
    let total = 0;
    for (const entry of entries) {
      const shown = (!kind.value || entry.dataset.kind === kind.value)
        && (!country.value || entry.dataset.countries.split(" ").includes(country.value))
        && tokens.every(part => entry.dataset.search.includes(part));
      entry.hidden = !shown;
      total += Number(shown);
    }
    count.textContent = total + " találat";
    empty.hidden = total !== 0;
  }
  void import("/autocomplete.mjs?v=1").then(({attachSuggestions})=>
    attachSuggestions(query,()=>entries.filter(entry=>(!kind.value||entry.dataset.kind===kind.value)&&
      (!country.value||entry.dataset.countries.split(" ").includes(country.value)))
      .map(entry=>entry.querySelector("h2, h3")?.textContent?.trim()))).catch(()=>{});
  query.addEventListener("input", filter);
  kind.addEventListener("change", filter);
  country.addEventListener("change", filter);
  box.hidden = false;
  filter();
})();
