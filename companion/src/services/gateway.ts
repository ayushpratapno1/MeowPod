import type { CatId, MediaSnapshot, ViewMode } from '../types/model.ts';

export const GATEWAY_URL = 'ws://127.0.0.1:8765';
export type GatewayPhase = 'disconnected' | 'connecting' | 'connected' | 'retrying';
export type GatewayDevice = {
  firmware?: string; protocol?: string; relayVersion?: string;
  canPhoto?: boolean; hasPhoto?: boolean; imageVisible?: boolean;
  canSetCat?: boolean; cat?: CatId | null; displayRevision?: number | null;
  connected: boolean; error: string; mode: ViewMode | null; generation: number;
  window: number | null; metadataAck: boolean;
  artwork: 'pending' | 'missing' | 'transferring' | 'verified' | 'cached'; displayed: boolean;
};
export type LiveMedia = MediaSnapshot & { trackId: number; artId: number; source: string; cover?: string };
export type GatewaySnapshot = { media: LiveMedia | null; device: GatewayDevice; sourceStatus: 'active' | 'waiting' | 'unavailable' };
export const EMPTY_GATEWAY: GatewayDevice = {
  connected:false, error:'', mode:null, generation:0, window:null, metadataAck:false, artwork:'pending', displayed:false,
};

function isRecord(x: unknown): x is Record<string, unknown> {
  return typeof x === 'object' && x !== null && !Array.isArray(x);
}
function uint(x: unknown): x is number {
  return typeof x === 'number' && Number.isInteger(x) && x >= 0 && x <= 0xffffffff;
}
function seconds(x: unknown): x is number {
  return typeof x === 'number' && Number.isFinite(x) && x >= 0 && x <= 86400;
}
const MAX_TEXT_POINTS = 256;
function str(x: unknown): x is string {
  // Python slices by Unicode code point. Each takes one or two UTF-16 units here.
  if (typeof x !== 'string' || x.length > 2 * MAX_TEXT_POINTS) return false;
  return x.length <= MAX_TEXT_POINTS || Array.from(x).length <= MAX_TEXT_POINTS;
}

/** Reject invalid data and only reuse a cover when the exact artwork ID matches. */
export function parseSnapshot(value: unknown, previous: GatewaySnapshot | null): GatewaySnapshot | null {
  if (!isRecord(value) || value.type !== 'snapshot' || !isRecord(value.device)) return null;
  const sourceStatus = value.sourceStatus;
  if (sourceStatus !== 'active' && sourceStatus !== 'waiting' && sourceStatus !== 'unavailable') return null;
  const d = value.device;
  if (typeof d.connected !== 'boolean' || !str(d.error) || !(d.mode === null || d.mode === 'cats' || d.mode === 'music') ||
      !uint(d.generation) || !(d.window === null || d.window === 1 || d.window === 2 || d.window === 4) ||
      typeof d.metadataAck !== 'boolean' || typeof d.displayed !== 'boolean' ||
      !(d.artwork === 'pending' || d.artwork === 'missing' || d.artwork === 'transferring' || d.artwork === 'verified' || d.artwork === 'cached')) return null;
  const cat = d.cat ?? null;
  const revision = d.displayRevision ?? null;
  if ((cat !== null && cat !== 'scuba' && cat !== 'banana' && cat !== 'happy') ||
      (revision !== null && !uint(revision)) || (cat === null) !== (revision === null)) return null;
  const version = (x:unknown) => typeof x==='string' && /^[a-zA-Z0-9.+-]{1,32}$/.test(x) ? x : undefined;
  const device: GatewayDevice = { canSetCat:d.connected && cat !== null && d.canSetCat === true, cat:d.connected?cat:null, displayRevision:d.connected?revision:null,
    firmware:d.connected?version(d.firmware):undefined, protocol:d.connected?version(d.protocol):undefined,
    relayVersion:version(d.relayVersion),
    canPhoto:d.connected && d.canPhoto === true, hasPhoto:d.connected && d.hasPhoto === true,
    imageVisible:d.connected && d.imageVisible === true,
    connected:d.connected, error:d.error, mode:d.connected?d.mode:null,
    generation:d.generation, window:d.window, metadataAck:d.connected&&d.metadataAck,
    artwork:d.connected?d.artwork:'pending', displayed:d.connected&&d.displayed };
  const m = value.media;
  if (m === null) return {media:null, device, sourceStatus};
  if (!isRecord(m) || !uint(m.trackId) || !uint(m.artId) || !str(m.title) || !str(m.artist) || !str(m.source) ||
      !(m.provider === 'spotify' || m.provider === 'apple' || m.provider === 'youtube' || m.provider === 'other') ||
      !(m.duration === null || seconds(m.duration)) || !seconds(m.position) || typeof m.playing !== 'boolean') return null;
  let cover: string | undefined;
  if (m.artId) {
    if (typeof m.cover === 'string' && m.cover.length <= 100000 && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(m.cover)) cover = m.cover;
    else if (previous?.media?.artId === m.artId) cover = previous.media.cover;
  }
  return { device, sourceStatus, media: {trackId:m.trackId, artId:m.artId, title:m.title, artist:m.artist, source:m.source, provider:m.provider,
    position:m.duration === null ? m.position : Math.min(m.position,m.duration), duration:m.duration,
    playing:m.playing, artwork:cover?'live':'missing', cover} };
}

export const PROVIDER_LABELS = { spotify:'Spotify', apple:'Apple Music', youtube:'YouTube Music', other:'Other media' };
