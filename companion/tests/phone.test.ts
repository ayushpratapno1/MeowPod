import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matchesPod, phoneState, providerName } from '../src/services/phone.ts';
import { EMPTY_GATEWAY } from '../src/services/gateway.ts';

const media = { title:'Track', artist:'A', source:'com.amazon.mp3', duration:180000,
  position:42000, playing:true, cover:'AAAA' };
const frame = { revision:12, access:'active', media } as const;

test('phone-only playback supports named and generic Android players', () => {
  const current = phoneState(frame);
  assert.equal(current.media?.position,42);
  assert.equal(current.media?.duration,180);
  assert.equal(current.phase,'disconnected');
  assert.equal(current.player,'Amazon Music');
  assert.equal(providerName('com.spotify.music'),'Spotify');
  assert.equal(providerName('com.apple.android.music'),'Apple Music');
  assert.equal(providerName('com.google.android.apps.youtube.music'),'YouTube Music');
  assert.equal(providerName('local.player'),'local.player');
});

test('reuse artwork only on the same revision and clear all data on revocation', () => {
  const first = phoneState(frame);
  const next = {...frame,media:{...media,cover:undefined, duration:0,playing:false}};
  assert.equal(phoneState(next,first).media?.cover,'data:image/jpeg;base64,AAAA');
  const changed = phoneState({...next,revision:13},first);
  assert.equal(changed.media?.artwork,'missing');
  assert.equal(changed.media?.duration,null);
  assert.equal(changed.media?.playing,false);
  for (const access of ['denied','waiting','idle','unavailable'] as const)
    assert.equal(phoneState({...frame,access},first).media,null);
});

test('a new phone frame cannot inherit device ACKs from the previous one', () => {
  const relay = {phase:'connected', revision:12,
    device:{...EMPTY_GATEWAY,connected:true,metadataAck:true,displayed:true,artwork:'cached'}} as const;
  assert.equal(phoneState({...frame,relay}).snapshot?.device.metadataAck,true);
  const next = phoneState({...frame,relay,revision:13}).snapshot?.device;
  assert.equal(next?.metadataAck,false);
  assert.equal(next?.displayed,false);
  assert.equal(next?.artwork,'pending');
  assert.equal(phoneState({...frame,relay,access:'denied'}).snapshot,null);
});

test('remote cat selection needs explicit support and confirmed device state', () => {
  const device = {...EMPTY_GATEWAY,connected:true,cat:'happy',displayRevision:3,mode:'music'};
  const relay = {phase:'connected',pending:'banana',device} as const;
  const previous = phoneState({...frame,relay});
  assert.equal(previous.snapshot?.device.canSetCat,false);
  const current = phoneState({...frame,relay:{...relay,device:{...device,canSetCat:true}}});
  assert.equal(current.pending,'banana');
  assert.equal(current.snapshot?.device.cat,'happy');
  assert.equal(current.snapshot?.device.mode,'music');
  assert.equal(current.snapshot?.device.canSetCat,true);
});

test('image mode, progress and photo availability follow the paired Pod', () => {
  const relay = {phase:'connected', revision:12, pending:'upload', percent:74,
    device:{...EMPTY_GATEWAY,connected:true,canPhoto:true,hasPhoto:true,imageVisible:true}} as const;
  const state = phoneState({...frame,relay});
  assert.equal(state.snapshot?.device.imageVisible,true);
  assert.equal(state.snapshot?.device.hasPhoto,true);
  assert.equal(state.pending,'upload');
  assert.equal(state.percent,74);
  const lost = phoneState({...frame,relay:{...relay,device:{...relay.device,connected:false}}});
  assert.equal(lost.snapshot?.device.canPhoto,false);
  assert.equal(lost.snapshot?.device.hasPhoto,false);
  assert.equal(lost.snapshot?.device.imageVisible,false);
});

test('only a matching confirmed upload appears and identical pixels cannot replace it', () => {
  const photo = {id:'a', pixels:'red', preview:'first'};
  const relay = {phase:'connected', photoId:'a',
    device:{...EMPTY_GATEWAY, connected:true, hasPhoto:true, imageVisible:true}} as const;
  const first = phoneState({...frame,photo,relay});
  assert.equal(first.confirmedPhoto,photo);
  assert.ok(matchesPod({...photo,id:'adjusted'},first.confirmedPhoto));
  const draft = {id:'b',pixels:'blue',preview:'new'};
  assert.ok(!matchesPod(draft,first.confirmedPhoto));
  const pending = phoneState({...frame,relay:{...relay,pending:'upload'},photo:draft},first);
  assert.equal(pending.confirmedPhoto,photo);
  const cancelled = phoneState({...frame,relay},pending);
  assert.equal(cancelled.confirmedPhoto,photo);
  const next = phoneState({...frame,relay:{...relay,photoId:'b'},photo:draft},cancelled);
  assert.equal(next.confirmedPhoto,draft);
  assert.equal(phoneState({...frame,relay},next).confirmedPhoto,null);
  assert.equal(phoneState({...frame,relay:{...relay,device:{...relay.device,hasPhoto:false}}},first).confirmedPhoto,null);
  assert.equal(phoneState(frame,first).confirmedPhoto,null);
});


test('direct BLE requires confirmation and clears the session on access loss',()=>{
  const relay = {session:7,ble:'confirm',phase:'connecting'} as const;
  const confirm = phoneState({...frame,relay});
  assert.equal(confirm.session,7);
  assert.equal(confirm.ble,'confirm');
  assert.equal(confirm.snapshot,null);
  const device = {...EMPTY_GATEWAY,connected:true,window:1,artwork:'missing',metadataAck:true};
  const direct = phoneState({...frame,relay:{...relay,device,phase:'connected',ble:'sharing',revision:12}});
  assert.equal(direct.snapshot?.device.metadataAck,true);
  assert.equal(direct.snapshot?.device.canPhoto,false);
  assert.equal(phoneState({...frame,relay,access:'denied'},direct).ble,undefined);
});
