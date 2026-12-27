import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parsePairing } from '../src/services/pairing.ts';
import { phoneState } from '../src/services/phone.ts';
import { EMPTY_GATEWAY } from '../src/services/gateway.ts';

test('scan requires private address, version, exact pin and token',()=>{
  const suffix='/'+ 'a'.repeat(43)+'/'+'Z'.repeat(32);
  const prefix='MEOWPOD:1:';
  for (const ip of ['192.168.1.5','10.2.3.4','172.31.0.1']) {
    const code=ip+suffix;
    assert.deepEqual(parsePairing(prefix+code,true),{ip,code});
    assert.deepEqual(parsePairing(code,false),{ip,code});
    assert.equal(parsePairing(code,true),null);
  }
  for (const ip of ['8.8.8.8','127.0.0.1','172.32.1.1','10.0.0.256','192.168.1.01','example.com'])
    assert.equal(parsePairing(prefix+ip+suffix,true),null);
  for (const raw of ['https://','MEOWPOD:2:','',prefix+' '])
    assert.equal(parsePairing(raw+'10.0.0.1'+suffix,true),null);
  assert.equal(parsePairing(prefix+'10.0.0.1'+suffix+'x',true),null);
});
test('version labels cannot leak across disconnects',()=>{
  const device={...EMPTY_GATEWAY,connected:true, firmware:'0.8.2-beta.7',protocol:'V1',relayVersion:'0.8.2'};
  const frame={revision:1,access:'idle',appVersion:'test',relay:{phase:'connected',device}} as const;
  const state=phoneState(frame);
  assert.equal(state.appVersion,'test');
  assert.equal(state.snapshot?.device.firmware,device.firmware);
  const lost=phoneState({...frame, relay:{...frame.relay,device:{...device,connected:false}}},state);
  assert.equal(lost.snapshot?.device.firmware,undefined);
  assert.equal(lost.snapshot?.device.protocol,undefined);
  assert.equal(lost.snapshot?.device.relayVersion,'0.8.2');
});
