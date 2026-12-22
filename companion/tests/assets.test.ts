import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync } from 'node:fs';

test('cat animation and reduced-motion assets use distinct Android resource names', () => {
  const files = readdirSync(new URL('../assets/cats/', import.meta.url));
  const ids = files.map(file => file.replace(/\.[^.]+$/, '').toLowerCase().replace(/[^a-z0-9_]/g, ''));
  assert.equal(new Set(ids).size, files.length);
  for (const cat of ['scuba','banana','happy']) {
    assert.ok(files.includes(cat + '.gif'));
    assert.ok(files.includes(cat + '_still.png'));
  }
});
