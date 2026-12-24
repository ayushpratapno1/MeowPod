import type { DeviceState, MediaSnapshot, Scenario, ViewMode, CatId, Preferences } from '../types/model';

export const DEFAULT_PREFERENCES: Preferences = { theme: 'dark', autoReconnect: true, reduceMotion: false };
export const INITIAL_DEVICE: DeviceState = { demo: false, mode: null, cat: 'scuba', media: null, scenario: 'playing' };

export function parsePreferences(value: unknown): Preferences {
  if (!value || typeof value !== 'object') return DEFAULT_PREFERENCES;
  const p = value as Partial<Preferences>;
  return {
    ...(p.favoriteCat === 'scuba' || p.favoriteCat === 'banana' || p.favoriteCat === 'happy'
      ? { favoriteCat:p.favoriteCat } : {}),
    theme: p.theme === 'light' || p.theme === 'system' || p.theme === 'dark' ? p.theme : 'dark',
    autoReconnect: typeof p.autoReconnect === 'boolean' ? p.autoReconnect : true,
    reduceMotion: typeof p.reduceMotion === 'boolean' ? p.reduceMotion : false,
  };
}

/** Development preview only. This adapter has no network or hardware side effects. */
function sample(scenario: Scenario, position = 104): MediaSnapshot | null {
  if (scenario === 'no-session') return null;
  return {
    title: 'Iraaday', artist: 'Abdul Hannan, Rovalio', provider: 'spotify',
    duration: scenario === 'unknown-duration' ? null : 200,
    position: scenario === 'unknown-duration' ? position : Math.min(position, 200),
    playing: scenario !== 'paused',
    artwork: scenario === 'no-cover' ? 'missing' : 'sample',
  };
}

export function startDemo(): DeviceState {
  return { ...INITIAL_DEVICE, demo: true, mode: 'cats', media: sample('playing') };
}
export function stopDemo(): DeviceState { return { ...INITIAL_DEVICE }; }

export function chooseMode(s: DeviceState, mode: ViewMode): DeviceState {
  return s.demo ? { ...s, mode } : s;
}
export function chooseCat(s: DeviceState, cat: CatId): DeviceState {
  return { ...s, cat };
}
export function chooseScenario(s: DeviceState, scenario: Scenario): DeviceState {
  if (!s.demo) return s;
  return { ...s, scenario, media: sample(scenario, s.media?.position ?? 104) };
}
export function advance(s: DeviceState, elapsedSeconds: number): DeviceState {
  if (!s.demo || !s.media?.playing || !Number.isFinite(elapsedSeconds) || elapsedSeconds <= 0) return s;
  const m = s.media;
  const position = m.duration === null ? m.position + elapsedSeconds : Math.min(m.duration, m.position + elapsedSeconds);
  const playing = m.duration === null || position < m.duration;
  return { ...s, media: { ...m, position, playing } };
}
export function timeLabel(seconds: number | null): string {
  if (seconds === null || !Number.isFinite(seconds) || seconds < 0) return '—:—';
  const t = Math.floor(seconds);
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`;
}
export function fraction(m: MediaSnapshot | null): number {
  if (!m || !m.duration || !Number.isFinite(m.position) || !Number.isFinite(m.duration) || m.duration <= 0) return 0;
  return Math.max(0, Math.min(1, m.position / m.duration));
}
