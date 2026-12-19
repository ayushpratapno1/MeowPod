import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { AccessibilityInfo, useColorScheme } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { advance, chooseCat, chooseMode, chooseScenario, DEFAULT_PREFERENCES, INITIAL_DEVICE, parsePreferences, startDemo, stopDemo } from '../services/demo';
import type { CatId, DeviceState, Preferences, Scenario, ViewMode } from '../types/model';
import { themes, type Palette } from '../theme/tokens';

type AppContext = {
  device: DeviceState; preferences: Preferences; colors: Palette; dark: boolean; motion: boolean;
  ready: boolean; persistenceError: boolean;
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
  const [device, setDevice] = useState(INITIAL_DEVICE);
  const [osReduceMotion, setOsReduceMotion] = useState(false);
  const system = useColorScheme();
  const dark = prefs.theme === 'dark' || (prefs.theme === 'system' && system !== 'light');

  useEffect(() => {
    let alive = true;
    AsyncStorage.getItem(STORAGE_KEY).then(raw => {
      if (alive && raw) setPrefs(parsePreferences(JSON.parse(raw)));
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

  const value = useMemo<AppContext>(() => ({
    device, preferences: prefs, colors: dark ? themes.dark : themes.light, dark,
    motion: !prefs.reduceMotion && !osReduceMotion, ready, persistenceError,
    updatePreferences: patch => setPrefs(p => ({ ...p, ...patch })),
    enterDemo: () => setDevice(startDemo()), leaveDemo: () => setDevice(stopDemo()),
    selectMode: mode => setDevice(s => chooseMode(s, mode)),
    selectCat: cat => setDevice(s => chooseCat(s, cat)),
    setScenario: scenario => setDevice(s => chooseScenario(s, scenario)),
  }), [device,prefs,dark,osReduceMotion,ready,persistenceError]);

  return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useApp(): AppContext {
  const context = useContext(Context);
  if (!context) throw new Error('AppProvider missing');
  return context;
}
