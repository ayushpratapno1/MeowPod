import type { MediaSnapshot } from '../types/model.ts';
import { EMPTY_GATEWAY, parseSnapshot, type GatewayPhase, type GatewaySnapshot } from './gateway.ts';

export type Access = 'denied' | 'waiting' | 'idle' | 'active' | 'unavailable';
export const ACCESS_TEXT: Record<Access, string> = {
  denied: 'Music access is off',
  waiting: 'Waiting for Android to connect the music listener',
  idle: 'Access granted · open a music app and play a track',
  active: 'Reading Android media',
  unavailable: 'Music listener unavailable · reopen MeowPod',
};

type NativeTrack = {
  source: string; title: string; artist: string; duration: number;
  position: number; playing: boolean; cover?: string | null;
};
export type PhotoFrame = {id:string; pixels:string; preview:string};
export function matchesPod(draft?:PhotoFrame | null, confirmed?:PhotoFrame | null) {
  return !!draft && !!confirmed && draft.pixels === confirmed.pixels;
}

export type BleStage = 'scanning' | 'connecting' | 'pairing' | 'confirm' | 'sharing';
type Frame = {
  appVersion?: string;
  photo?: PhotoFrame;
  revision: number; access: Access; media?: NativeTrack | null;
  relay?: { ble?: BleStage; session?: number; photoId?: string; phase?: GatewayPhase; pending?: string; percent?: number; result?: string; error?: string;
    device?: unknown; revision?: number };
};

export function providerName(source: string) {
  if (source === 'com.spotify.music' || source === 'com.spotify.lite') return 'Spotify';
  if (source === 'com.apple.android.music') return 'Apple Music';
  if (source === 'com.google.android.apps.youtube.music') return 'YouTube Music';
  if (source === 'com.amazon.mp3') return 'Amazon Music';
  return source;
}

export function phoneState(frame: Frame, previous?: { confirmedPhoto?:PhotoFrame | null; revision: number; media: MediaSnapshot | null }) {
  const track = frame.access === 'active' && frame.media;
  let media: MediaSnapshot | null = null;
  if (track) {
    const cover = track.cover === undefined && previous?.revision === frame.revision
      ? previous.media?.cover : track.cover ? 'data:image/jpeg;base64,' + track.cover : undefined;
    const duration = track.duration > 0 ? track.duration / 1000 : null;
    media = {
      title: track.title, artist: track.artist, provider: 'other', duration,
      position: Math.min(duration ?? Infinity, Math.max(0, track.position / 1000)),
      playing: track.playing, artwork: cover ? 'live' : 'missing', cover,
    };
  }
  const relay = frame.access === 'active' || frame.access === 'idle' ? frame.relay : undefined;
  const phase = relay?.phase ?? 'disconnected';
  let snapshot: GatewaySnapshot | null = null;
  if (phase === 'connected' && relay?.device) {
    snapshot = parseSnapshot({type:'snapshot', device:relay.device, media:null, sourceStatus:'active'}, null);
    if (snapshot && (!media || relay.revision !== frame.revision)) {
      snapshot.device = {...snapshot.device, metadataAck:false, artwork:EMPTY_GATEWAY.artwork, displayed:false};
    }
  }
  // Reuse a preview only while the same upload is confirmed on this connection.
  const id = snapshot?.device.hasPhoto ? relay?.photoId : undefined;
  const confirmedPhoto = id && frame.photo?.id === id ? frame.photo
    : id && previous?.confirmedPhoto?.id === id ? previous.confirmedPhoto : null;
  return {
    ble:relay?.ble, session:relay?.session,
    appVersion:frame.appVersion, confirmedPhoto,
    revision: frame.revision, media, access: frame.access, player: track ? providerName(track.source) : '',
    phase, snapshot, error: relay?.error ?? '', result: relay?.result ?? '',
    percent: Math.max(0, Math.min(100, relay?.percent ?? 0)),
    pending: relay?.pending === 'upload' || relay?.pending === 'cancelling' ||
      relay?.pending === 'clear' || relay?.pending === 'show' || relay?.pending === 'scuba' || relay?.pending === 'banana' || relay?.pending === 'happy' || relay?.pending === 'music' || relay?.pending === 'cats' ? relay.pending : null,
  } as const;
}
