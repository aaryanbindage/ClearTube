// Runs extension/src/inject.js in a fake page world and checks ad stripping.
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const src = readFileSync(new URL('../extension/src/inject.js', import.meta.url), 'utf8');

function makePage({ off = false } = {}) {
  const attrs = new Set(off ? ['data-cleartube-off'] : []);
  const events = [];
  class FakeResponse {
    constructor(body) { this.body = body; }
    json() { return Promise.resolve(JSON.parse(this.body)); }
  }
  const nativeParse = JSON.parse;
  const ctx = {
    document: {
      documentElement: { hasAttribute: (a) => attrs.has(a) },
      dispatchEvent: (e) => events.push(e.detail),
    },
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init.detail; } },
    Response: FakeResponse,
    JSON: { parse: nativeParse, stringify: JSON.stringify },
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(src, ctx);
  return { ctx, events };
}

const player = () => ({
  videoDetails: { videoId: 'abc' },
  streamingData: { formats: [1] },
  adPlacements: [{ ad: 1 }],
  playerAds: [{ ad: 2 }],
  adSlots: [{ ad: 3 }],
});

let passed = 0;
const test = async (name, fn) => { await fn(); passed++; console.log('ok -', name); };

await test('JSON.parse strips ad keys from a player response', () => {
  const { ctx, events } = makePage();
  const out = ctx.JSON.parse(JSON.stringify(player()));
  assert.equal(out.adPlacements, undefined);
  assert.equal(out.playerAds, undefined);
  assert.equal(out.adSlots, undefined);
  assert.equal(out.videoDetails.videoId, 'abc');
  assert.deepEqual(events, [3]);
});

await test('JSON.parse strips nested playerResponse in page chunks', () => {
  const { ctx } = makePage();
  const out = ctx.JSON.parse(JSON.stringify([{ page: 'watch' }, { playerResponse: player() }]));
  assert.equal(out[1].playerResponse.adPlacements, undefined);
  assert.ok(out[1].playerResponse.streamingData);
});

await test('JSON.parse leaves unrelated JSON untouched', () => {
  const { ctx, events } = makePage();
  assert.deepEqual(ctx.JSON.parse('{"a":1}'), { a: 1 });
  assert.equal(events.length, 0);
});

await test('Response.json() strips ad keys (fetch path)', async () => {
  const { ctx } = makePage();
  const out = await new ctx.Response(JSON.stringify(player())).json();
  assert.equal(out.adPlacements, undefined);
  assert.equal(out.videoDetails.videoId, 'abc');
});

await test('ytInitialPlayerResponse assignment is pruned', () => {
  const { ctx } = makePage();
  vm.runInContext('var ytInitialPlayerResponse = ' + JSON.stringify(player()) + ';', ctx);
  assert.equal(ctx.ytInitialPlayerResponse.playerAds, undefined);
  assert.equal(ctx.ytInitialPlayerResponse.videoDetails.videoId, 'abc');
});

await test('nothing is stripped when disabled', () => {
  const { ctx } = makePage({ off: true });
  const out = ctx.JSON.parse(JSON.stringify(player()));
  assert.ok(out.adPlacements);
});

console.log(`\n${passed} passed`);
