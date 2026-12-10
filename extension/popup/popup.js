const api = globalThis.browser ?? globalThis.chrome;
const $ = (id) => document.getElementById(id);

const render = ({ enabled, blocked }) => {
  $('enabled').checked = enabled;
  $('blocked').textContent = Number(blocked || 0).toLocaleString();
};

api.storage.local.get({ enabled: true, blocked: 0 }).then(render);

api.storage.onChanged.addListener(() => {
  api.storage.local.get({ enabled: true, blocked: 0 }).then(render);
});

$('enabled').addEventListener('change', (e) => {
  api.storage.local.set({ enabled: e.target.checked });
  $('hint').hidden = false;
});

$('reset').addEventListener('click', () => api.storage.local.set({ blocked: 0 }));
