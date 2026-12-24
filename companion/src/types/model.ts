export type ThemeChoice = 'dark' | 'light' | 'system';
export type ViewMode = 'cats' | 'music';
export type CatId = 'scuba' | 'banana' | 'happy';
export type Scenario = 'playing' | 'paused' | 'no-session' | 'no-cover' | 'unknown-duration';
export type MediaSnapshot = {
  title: string;
  artist: string;
  provider: 'spotify' | 'apple' | 'youtube' | 'other';
  duration: number | null;
  position: number;
  playing: boolean;
  artwork: 'sample' | 'missing' | 'live';
  cover?: string;
};
export type DeviceState = {
  demo: boolean;
  mode: ViewMode | null;
  cat: CatId;
  media: MediaSnapshot | null;
  scenario: Scenario;
};
export type Preferences = {
  favoriteCat?: CatId;
  theme: ThemeChoice;
  autoReconnect: boolean;
  reduceMotion: boolean;
};
