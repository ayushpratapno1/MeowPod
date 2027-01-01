import { useEffect, useRef, useState } from 'react';
import { AppState, Platform, PermissionsAndroid } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import type { CatId, ViewMode } from '../types/model';
import { useWebGateway } from './useWebGateway';
import { phoneState } from './phone';

type PhotoAction = 'upload' | 'show' | 'clear' | 'cancel';
type Reader = {
  scanBle: () => Promise<void>;
  approveBle: (session:number) => Promise<void>;
  scanPairing: () => Promise<string | null>;
  adjustPhoto: (id: string) => Promise<string | null>;
  discardPhoto: (id: string) => void;
  pickPhoto: () => Promise<string | null>;
  photo: (action: PhotoAction, id: string) => Promise<void>;
  read: (revision: number, lastPhoto:string) => Promise<string>;
  settings: () => Promise<void>;
  connect: (code: string, retry: boolean) => Promise<void>;
  disconnect: () => Promise<void>;
  retry: (enabled: boolean) => Promise<void>;
  selectCat: (cat: CatId) => Promise<void>;
  selectMode: (mode: ViewMode) => Promise<void>;
};
const android = Platform.OS === 'android';
const reader = android ? requireOptionalNativeModule<Reader>('MeowMedia') : null;
export function discardPhoto(id:string) { reader?.discardPhoto(id); }
const unavailable = phoneState({ access:'unavailable', revision:-1 });

export function useGateway(autoReconnect: boolean) {
  const web = useWebGateway(autoReconnect);
  const [phone, setPhone] = useState(unavailable);
  const [error, setError] = useState('');
  const latest = useRef(unavailable);

  useEffect(() => {
    if (!reader) return;
    const native = reader;
    // Repeated idle snapshots are byte-identical. Never retain large photo or cover payloads here.
    let previousRaw = '';
    let running = false;
    let disposed = false;
    async function refresh() {
      if (running || disposed || AppState.currentState !== 'active') return;
      running = true;
      try {
        const raw = await native.read(latest.current.revision, latest.current.confirmedPhoto?.id ?? '');
        if (!disposed && raw !== previousRaw) {
          latest.current = phoneState(JSON.parse(raw), latest.current);
          previousRaw = raw.length <= 2048 ? raw : '';
          setPhone(latest.current);
        }
      } catch {
        if (!disposed) { previousRaw = ''; latest.current = unavailable; setPhone(unavailable); }
      } finally { running = false; }
    }
    const sub = AppState.addEventListener('change', state => {
      if (state === 'active') void refresh();
    });
    void refresh();
    const interval = setInterval(refresh, 750);
    return () => { disposed = true; sub.remove(); clearInterval(interval); };
  }, []);

  useEffect(() => {
    reader?.retry(autoReconnect).catch(() => setError('Could not update the reconnect preference.'));
  }, [autoReconnect]);

  if (!android) return { ...web, phone:null };
  function perform(action?: Promise<void>) {
    setError('');
    action?.catch(() => setError('Android could not complete this action. Check notification access in Settings.'));
  }
  async function scanBle() {
    if (!reader) return false;
    setError('');
    try {
      const p = PermissionsAndroid.PERMISSIONS;
      const permissions = Number(Platform.Version) >= 31
        ? [p.BLUETOOTH_SCAN, p.BLUETOOTH_CONNECT] : [p.ACCESS_FINE_LOCATION];
      const results = await PermissionsAndroid.requestMultiple(permissions);
      if (permissions.some(key => results[key] !== PermissionsAndroid.RESULTS.GRANTED)) {
        setError('Allow Bluetooth discovery in Android settings to scan. QR pairing remains available.');
        return false;
      }
      await reader.scanBle();
      return true;
    } catch {
      setError('Could not start Bluetooth discovery. Check permissions and Bluetooth.');
      return false;
    }
  }
  return {
    ...phone, error: error || phone.error, supported:!!reader,
    phone: { ...phone,
      scanBle: reader?.scanBle ? scanBle : null,
      approveBle: (session:number) => perform(reader?.approveBle(session)),
      scanPairing: reader?.scanPairing ? () => reader.scanPairing() : null,
      adjustPhoto: (id:string) => reader?.adjustPhoto(id),
      pickPhoto: reader?.pickPhoto ? () => reader.pickPhoto() : null,
      photo: (action:PhotoAction, id='') => perform(reader?.photo(action, id)),
      settings: () => perform(reader?.settings()) },
    connect: (code:string) => perform(reader?.connect(code.trim(), autoReconnect)),
    disconnect: () => perform(reader?.disconnect()),
    applyCat: (cat:CatId) => perform(reader?.selectCat(cat)),
    selectMode: (mode:ViewMode) => perform(reader?.selectMode(mode)),
  };
}
