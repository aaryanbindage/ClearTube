// ClearTube — background service worker: settings, stats, toolbar badge.
const api = globalThis.browser ?? globalThis.chrome;

const DEFAULTS = { enabled: true, blocked: 0 };

const setBadge = async () => {
  const { enabled, blocked } = await api.storage.local.get(DEFAULTS);
  const text = !enabled ? 'off' : blocked > 999 ? '999+' : blocked ? String(blocked) : '';
  await api.action.setBadgeText({ text });
  await api.action.setBadgeBackgroundColor?.({ color: enabled ? '#e5383b' : '#6b7280' });
};

const applyRules = async (enabled) => {
  await api.declarativeNetRequest.updateEnabledRulesets(
    enabled ? { enableRulesetIds: ['ad_rules'] } : { disableRulesetIds: ['ad_rules'] }
  );
};

api.runtime.onInstalled.addListener(async () => {
  const current = await api.storage.local.get(DEFAULTS);
  await api.storage.local.set(current);
  await applyRules(current.enabled);
  await setBadge();
});

api.runtime.onStartup?.addListener(setBadge);

api.runtime.onMessage.addListener((msg) => {
  if (msg?.type !== 'blocked') return;
  api.storage.local.get(DEFAULTS).then(({ blocked }) =>
    api.storage.local.set({ blocked: blocked + (msg.count || 1) })
  );
});

api.storage.onChanged.addListener(async (changes) => {
  if (changes.enabled) await applyRules(changes.enabled.newValue);
  if (changes.enabled || changes.blocked) await setBadge();
});
