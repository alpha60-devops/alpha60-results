/* Add the collections which contain this exact annual sample. The search link also works offline from this map. */
(() => {
  const nav = document.querySelector('[data-collection-audit]');
  const source = document.currentScript;
  if (!nav || !source) return;
  const url = new URL('collection-audits.json', source.src);
  fetch(url).then(response => {
    if (!response.ok) throw Error('Collection directory unavailable');
    return response.json();
  }).then(({audits, collections}) => {
    const sample = new URL(location.pathname, url.origin).href;
    for (const id of audits[sample] || []) {
      const entry = collections[id];
      if (!entry || new URL(entry.url).origin !== url.origin) continue;
      const link = document.createElement('a');
      link.href = entry.url;
      link.textContent = entry.title;
      nav.append(' · ', link);
    }
  }).catch(() => { /* The native link still opens the sample in the hub. */ });
})();
