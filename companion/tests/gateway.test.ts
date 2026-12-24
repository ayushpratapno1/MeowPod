/// <reference types="node" />
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EMPTY_GATEWAY, parseSnapshot } from '../src/services/gateway.ts';

const cover='data:image/jpeg;base64,AAAA';
const source={trackId:1,artId:10,title:'Song',artist:'Artist',provider:'apple',source:'AppleMusic',position:12,duration:200,playing:true,cover};
const packet={type:'snapshot',sourceStatus:'active',media:source,device:{...EMPTY_GATEWAY,connected:true,window:4}};
test('live artwork is reused only for the same artwork ID',()=>{
  const first=parseSnapshot(packet,null)!;
  assert.equal(first.media?.artwork,'live');
  assert.equal(parseSnapshot({...packet,media:{...source,cover:undefined}},first)?.media?.cover,cover);
  const next=parseSnapshot({...packet,media:{...source,trackId:2,artId:11,cover:undefined}},first);
  assert.equal(next?.media?.artwork,'missing');
  assert.equal(next?.media?.cover,undefined);
});
test('live time preserves pause and unknown duration',()=>{
  const p=parseSnapshot({...packet,media:{...source,playing:false,duration:null}},null);
  assert.equal(p?.media?.playing,false);
  assert.equal(p?.media?.duration,null);
  assert.equal(p?.media?.position,12);
});
test('gateway text limits count Unicode code points like Python',()=>{
  const title = 'a'.repeat(255) + '🎵';
  const artist = '🎸'.repeat(256);
  const media = {...source, title, artist, source: title};
  const snapshot = parseSnapshot({...packet, media, device:{...packet.device, error:'🎧'.repeat(240)}},null);
  assert.equal(snapshot?.media?.title,title);
  assert.equal(snapshot?.media?.artist,artist);
  assert.equal(parseSnapshot({...packet, media:{...source, title:title+'a'}},null),null);
  assert.equal(parseSnapshot({...packet, media:{...source, artist:'a'.repeat(257)}},null),null);
});
test('invalid snapshot rejected and untrusted cover URL ignored',()=>{
  assert.equal(parseSnapshot({...packet,media:{...source,position:-1}},null),null);
  assert.equal(parseSnapshot({...packet,device:{...packet.device,mode:'image'}},null),null);
  assert.equal(parseSnapshot({...packet,media:{...source,cover:'https://example.com/image'}},null)?.media?.artwork,'missing');
});
test('disconnect clears mode and ACK claims',()=>{
  const p=parseSnapshot({...packet,device:{...packet.device,connected:false,mode:'music',metadataAck:true,displayed:true}},null);
  assert.equal(p?.device.mode,null);
  assert.equal(p?.device.metadataAck,false);
  assert.equal(p?.device.displayed,false);
});
test('no media clears previous cover',()=>{
  const p=parseSnapshot({...packet,media:null},parseSnapshot(packet,null));
  assert.equal(p?.media,null);
});

test('device cat is optional, validated and cleared on disconnect',()=>{
  const device={...packet.device,mode:'cats',cat:'happy',displayRevision:0};
  assert.equal(parseSnapshot({...packet,device},null)?.device.cat,'happy');
  assert.equal(parseSnapshot({...packet,device:{...device,cat:'other'}},null),null);
  assert.equal(parseSnapshot({...packet,device:{...device,connected:false}},null)?.device.cat,null);
});

test('favorite cat is validated separately from the current device selection', async()=>{
  const {parsePreferences} = await import('../src/services/demo.ts');
  assert.equal(parsePreferences({favoriteCat:'banana'}).favoriteCat,'banana');
  assert.equal(parsePreferences({favoriteCat:'other'}).favoriteCat,undefined);
});
