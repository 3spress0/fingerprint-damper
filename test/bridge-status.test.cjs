const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

const source = readFileSync(join(__dirname, '../src/bridge.js'), 'utf8');
test('bridge reports only the latest forwarded settings, without the page seed', async () => {
  const requests = [];
  const delivered = [];
  let receive;
  const origin = 'https://site.test';
  vm.runInNewContext(source, {
    location: { origin },
    document: { addEventListener() {}, dispatchEvent(event) { delivered.push(JSON.parse(event.detail)); } },
    CustomEvent: class { constructor(type, data) { this.detail = data.detail; } },
    browser: { runtime: {
      sendMessage: () => new Promise(resolve => requests.push(resolve)),
      onMessage: { addListener(fn) { receive = fn; } }
    }}
  });
  const status = () => receive({ type: 'tabConfigStatus' });
  assert.equal((await status()).waiting, true);
  receive({ type: 'configChanged' });
  const seed = 'b'.repeat(64);
  requests[1]({ seed, settings: { canvas: true, webgl: false }, allowlisted: true });
  await new Promise(setImmediate);
  assert.deepEqual(JSON.parse(JSON.stringify(await status())),
    { origin, allowlisted: true, seeded: true, canvas: true, webgl: false });
  requests[0]({ seed: 'a'.repeat(64), settings: { canvas: false }, allowlisted: false });
  await new Promise(setImmediate);
  assert.equal(delivered.length, 1, 'a stale config response must not overwrite the latest');
  assert.equal(delivered[0].seed, seed);
  assert.ok(!JSON.stringify(await status()).includes(seed));
});
