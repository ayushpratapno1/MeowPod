/// <reference types="node" />
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { INITIAL_DEVICE, startDemo, stopDemo, chooseMode, chooseCat, chooseScenario, advance, fraction, timeLabel, parsePreferences } from '../src/services/demo.ts';

test('initial state has no fabricated connection or mode',()=>{
  assert.equal(INITIAL_DEVICE.demo,false);
  assert.equal(INITIAL_DEVICE.mode,null);
  assert.equal(INITIAL_DEVICE.media,null);
  assert.strictEqual(chooseMode(INITIAL_DEVICE,'music'),INITIAL_DEVICE);
});
test('demo changes view without controlling media',()=>{
  const s=startDemo();
  const m=chooseMode(s,'music');
  assert.equal(m.mode,'music');
  assert.equal(m.media,s.media);
  assert.equal(chooseMode(m,'cats').media,m.media);
});
test('cat selection is local even when disconnected',()=>{
  const s=chooseCat(INITIAL_DEVICE,'banana');
  assert.equal(s.cat,'banana');
  assert.equal(s.demo,false);
  assert.equal(s.mode,null);
});
test('pause freezes time and retains sample artwork',()=>{
  const s=advance(startDemo(),4);
  const p=chooseScenario(s,'paused');
  assert.equal(p.media?.position,108);
  assert.strictEqual(advance(p,12),p);
  assert.equal(p.media?.artwork,'sample');
});
test('playing advances but clamps at the end',()=>{
  const s=advance(startDemo(),160);
  assert.equal(s.media?.position,200);
  assert.equal(s.media?.playing,false);
  assert.equal(fraction(s.media),1);
});
test('unavailable artwork, media or duration are explicit',()=>{
  const s=startDemo();
  assert.equal(chooseScenario(s,'no-cover').media?.artwork,'missing');
  assert.equal(chooseScenario(s,'no-session').media,null);
  const unknown=chooseScenario(s,'unknown-duration');
  assert.equal(unknown.media?.duration,null);
  assert.equal(fraction(unknown.media),0);
  assert.equal(advance(unknown,1).media?.position,105);
});
test('leaving demo clears media and view',()=>{
  assert.deepEqual(stopDemo(),INITIAL_DEVICE);
});
test('safe preference decoding and time formatting',()=>{
  assert.deepEqual(parsePreferences({theme:'light',autoReconnect:0,reduceMotion:true}),{theme:'light',autoReconnect:true,reduceMotion:true});
  assert.equal(parsePreferences(null).theme,'dark');
  assert.equal(timeLabel(null),'—:—');
  assert.equal(timeLabel(104.9),'1:44');
  assert.equal(timeLabel(-1),'—:—');
});
