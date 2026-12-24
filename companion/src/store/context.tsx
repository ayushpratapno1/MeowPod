import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { AccessibilityInfo, useColorScheme } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { advance, chooseCat, chooseMode, chooseScenario, DEFAULT_PREFERENCES, INITIAL_DEVICE, parsePreferences, startDemo, stopDemo } from '../services/demo';
import type { CatId, DeviceState, Preferences, Scenario, ViewMode } from '../types/model';
import { useGateway } from '../services/useGateway';
import { themes, type Palette } from '../theme/tokens';

type AppContext = {
  device: DeviceState; preferences: Preferences; colors: Palette; dark: boolean; motion: boolean;
  ready: boolean; persistenceError: boolean; gateway: ReturnType<typeof useGateway>;
  updatePreferences: (patch: Partial<Preferences>) => void;
  enterDemo: () => void; leaveDemo: () => void;
  selectMode: (mode: ViewMode) => void; selectCat: (cat: CatId) => void; setScenario: (scenario: Scenario) => void;
};
const STORAGE_KEY = 'meowpod.preferences.v1';
const Context = createContext<AppContext | undefined>(undefined);

export function AppProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState(DEFAULT_PREFERENCES);
  const [ready, setReady] = useState(false);
  const [persistenceError, setPersistenceError] = useState(false);
  const [localDevice, setDevice] = useState(INITIAL_DEVICE);
  const gateway = useGateway(prefs.autoReconnect);
  const live = gateway.phase === 'connected' && gateway.snapshot;
  const device: DeviceState = gateway.phone && !localDevice.demo
    ? { ...localDevice, mode:gateway.snapshot?.device.mode ?? null, media:gateway.phone.media }
    : live && !localDevice.demo ? { ...INITIAL_DEVICE, cat:localDevice.cat, mode:live.device.mode, media:live.media } : localDevice;
  const [osReduceMotion, setOsReduceMotion] = useState(false);
  const system = useColorScheme();
  const dark = prefs.theme === 'dark' || (prefs.theme === 'system' && system !== 'light');

  useEffect(() => {
    let alive = true;
    AsyncStorage.getItem(STORAGE_KEY).then(raw => {
      if (alive && raw) {
        const saved = parsePreferences(JSON.parse(raw));
        setPrefs(saved);
        const favorite = saved.favoriteCat;
        if (favorite) setDevice(s => s.demo ? s : chooseCat(s, favorite));
      }
    }).catch(() => { if (alive) setPersistenceError(true); }).finally(() => { if (alive) setReady(true); });
    return () => { alive = false; };
  }, []);
  useEffect(() => {
    if (!ready) return;
    AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(prefs)).catch(() => setPersistenceError(true));
  }, [prefs, ready]);
  useEffect(() => {
    let alive = true;
    AccessibilityInfo.isReduceMotionEnabled().then(v => { if (alive) setOsReduceMotion(v); }).catch(() => {});
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setOsReduceMotion);
    return () => { alive = false; subscription.remove(); };
  }, []);
  const playing = device.demo && !!device.media?.playing;
  useEffect(() => {
    if (!playing) return;
    let last = Date.now();
    const timer = setInterval(() => {
      const now = Date.now();
      const elapsed = Math.max(0, (now - last) / 1000);
      last = now;
      setDevice(s => advance(s, elapsed));
    }, 250);
    return () => clearInterval(timer);
  }, [playing]);

  const value: AppContext = {
    device, gateway, preferences: prefs, colors: dark ? themes.dark : themes.light, dark,
    motion: !prefs.reduceMotion && !osReduceMotion, ready, persistenceError,
    updatePreferences: patch => setPrefs(p => ({ ...p, ...patch })),
    enterDemo: () => { gateway.disconnect(); setDevice(startDemo()); }, leaveDemo: () => setDevice(prefs.favoriteCat ? chooseCat(stopDemo(), prefs.favoriteCat) : stopDemo()),
    selectMode: mode => { if (device.demo) setDevice(s => chooseMode(s, mode)); else gateway.selectMode(mode); },
    selectCat: cat => setDevice(s => chooseCat(s, cat)),
    setScenario: scenario => setDevice(s => chooseScenario(s, scenario)),
  };

  return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useApp(): AppContext {
  const context = useContext(Context);
  if (!context) throw new Error('AppProvider missing');
  return context;
}
