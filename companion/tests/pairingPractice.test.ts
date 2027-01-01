import { test } from 'node:test';
import assert from 'node:assert/strict';
import { initialPractice, practiceStep, samplePin, type Practice } from '../src/services/pairingPractice.ts';

function find(state: Practice) {
  const scan = practiceStep(state, {type:'start'});
  const attempt = scan.attempt;
  const connecting = practiceStep(scan,{type:'advance',from:'scanning',attempt});
  assert.equal(connecting.step,'connecting');
  const pairing = practiceStep(connecting,{type:'advance',from:'connecting',attempt});
  assert.equal(pairing.step,'pairing');
  return pairing;
}

test('practice requires the matching sample PIN and explicit consent',()=>{
  const pairing = find(initialPractice);
  const wrong = practiceStep(pairing,{type:'pin',value:'000000'});
  assert.equal(wrong.wrongPin,true);
  assert.equal(practiceStep(wrong,{type:'share'}).step,'pairing');
  const confirm = practiceStep(wrong,{type:'pin',value:samplePin(wrong)});
  assert.equal(confirm.step,'confirm');
  assert.equal(confirm.wrongPin,false);
  const shared = practiceStep(confirm,{type:'share'});
  assert.equal(shared.step,'sharing');
  assert.equal(practiceStep(shared,{type:'disconnect'}).step,'ended');
  assert.equal(practiceStep(shared,{type:'advance',from:'confirm',attempt:1}),shared);
});

test('cancelled and stale scan events cannot advance another attempt',()=>{
  const scan = practiceStep(initialPractice,{type:'start'});
  assert.equal(practiceStep(scan,{type:'start'}),scan);
  const cancelled = practiceStep(scan,{type:'cancel'});
  const retry = practiceStep(cancelled,{type:'start',missing:true});
  assert.equal(practiceStep(retry,{type:'advance',from:'scanning',attempt:scan.attempt}),retry);
  const missing = practiceStep(retry,{type:'advance',from:'scanning',attempt:retry.attempt});
  assert.equal(missing.step,'missing');
  assert.equal(find(missing).step,'pairing');
});

test('link loss and consent timeout require a fresh pairing',()=>{
  const pairing = find(initialPractice);
  const confirm = practiceStep(pairing,{type:'pin',value:samplePin(pairing)});
  const expired = practiceStep(confirm,{type:'advance',attempt:confirm.attempt,from:'confirm'});
  assert.equal(practiceStep(expired,{type:'share'}).step,'ended');
  const dropped = practiceStep(practiceStep(confirm,{type:'share'}),{type:'drop'});
  assert.equal(dropped.step,'lost');
  const next = find(dropped);
  assert.notEqual(samplePin(next),samplePin(pairing));
  assert.equal(practiceStep(next,{type:'pin',value:samplePin(pairing)}).wrongPin,true);
});
