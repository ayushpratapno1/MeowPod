import { useCallback, useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { GATEWAY_URL, parseSnapshot, type GatewayPhase, type GatewaySnapshot } from './gateway';
import type { CatId, ViewMode } from '../types/model';

export function useWebGateway(autoReconnect: boolean) {
  // The code lives only in memory. Never persist or send it to a non-loopback URL.
  const [token, setToken] = useState('');
  const [phase, setPhase] = useState<GatewayPhase>('disconnected');
  const [snapshot, setSnapshot] = useState<GatewaySnapshot | null>(null);
  const [error, setError] = useState('');
  const [pending, setPending] = useState<ViewMode | CatId | null>(null);
  const [result, setResult] = useState('');
  const socket = useRef<WebSocket | null>(null);
  const request = useRef<{id:number; timer:ReturnType<typeof setTimeout>} | null>(null);
  const nextId = useRef(0);
  const retry = useRef(autoReconnect);
  useEffect(() => { retry.current = autoReconnect; }, [autoReconnect]);

  const clearPending = useCallback(() => {
    if (request.current) clearTimeout(request.current.timer);
    request.current = null;
    setPending(null);
  }, []);

  useEffect(() => {
    if (!token || Platform.OS !== 'web') return;
    let disposed = false;
    let reconnect: ReturnType<typeof setTimeout> | undefined;
    let watchdog: ReturnType<typeof setTimeout> | undefined;
    let current: WebSocket | null = null;
    let delay = 1000;
    let latest: GatewaySnapshot | null = null;
    function open() {
      if (disposed) return;
      setPhase('connecting');
      latest = null;
      let authenticated = false;
      const ws = new WebSocket(GATEWAY_URL);
      current = socket.current = ws;
      const valid = () => !disposed && socket.current === ws;
      function arm() {
        clearTimeout(watchdog);
        watchdog = setTimeout(() => { if (valid()) ws.close(); }, 8000);
      }
      arm();
      ws.onopen = () => { if (valid()) ws.send(JSON.stringify({type:'auth',token})); };
      ws.onmessage = event => {
        if (!valid() || typeof event.data !== 'string' || event.data.length > 120000) return;
        let value;
        try { value = JSON.parse(event.data); } catch { ws.close(); return; }
        if (!value || typeof value !== 'object') { ws.close(); return; }
        if (value.type === 'ready' && value.version === 1 && !authenticated) {
          authenticated = true; setPhase('connected'); setError(''); delay = 1000; arm(); return;
        }
        if (!authenticated) { ws.close(); return; }
        if (value.type === 'snapshot') {
          const parsed = parseSnapshot(value, latest);
          if (!parsed) { ws.close(); return; }
          if (latest && latest.device.generation !== parsed.device.generation) {
            clearPending(); setResult('');
          }
          latest = parsed; setSnapshot(parsed); arm();
        } else if (value.type === 'result' && request.current?.id === value.id &&
                   typeof value.ok === 'boolean' && typeof value.detail === 'string') {
          clearPending(); setResult(value.detail.slice(0,240));
        }
      };
      ws.onerror = () => { if (valid()) setError('Gateway unavailable. Check the Python terminal.'); };
      ws.onclose = event => {
        if (!valid()) return;
        clearTimeout(watchdog); socket.current = null; setSnapshot(null); clearPending(); setResult('');
        if (event.code === 1008) {
          setError(event.reason || 'Pairing rejected. Check the code and close other tabs.');
          setPhase('disconnected'); setToken(''); return;
        }
        setError('Gateway connection lost. Start or check the Python gateway.');
        if (retry.current) {
          setPhase('retrying');
          reconnect = setTimeout(() => {
            if (retry.current) open();
            else { setPhase('disconnected'); setToken(''); }
          },delay);
          delay = Math.min(8000,delay*2);
        } else { setPhase('disconnected'); setToken(''); }
      };
    }
    open();
    return () => {
      disposed = true; clearTimeout(reconnect); clearTimeout(watchdog);
      if (socket.current === current) socket.current = null;
      current?.close();
      clearPending();
    };
  }, [token,clearPending]);

  const connect = (code: string) => {
    if (Platform.OS !== 'web' || !/^[A-Za-z0-9_-]{32}$/.test(code.trim())) {
      setError('Enter the 32-character pairing code printed by the gateway.'); return;
    }
    setError(''); setResult(''); setSnapshot(null);
    setPhase('connecting'); setToken(code.trim());
  };
  const disconnect = () => {
    setToken(''); setPhase('disconnected'); setSnapshot(null); setError(''); setResult(''); clearPending();
    const ws = socket.current; socket.current = null; ws?.close();
  };
  const send = (mode: ViewMode | CatId) => {
    const cat = mode !== 'music' && mode !== 'cats';
    if (cat && !snapshot?.device.canSetCat) return;
    if (!snapshot?.device.connected || socket.current?.readyState !== WebSocket.OPEN || request.current) return;
    const id = nextId.current = nextId.current % 0x7fffffff + 1;
    setPending(mode); setResult('');
    request.current = {id,timer:setTimeout(() => {
      clearPending(); setResult('Device command timed out. Check the connection.');
      socket.current?.close();
    },32000)};
    try { socket.current.send(JSON.stringify(cat ? {type:'set_cat',id,cat:mode} : {type:'set_view',id,mode})); }
    catch { clearPending(); setResult('Could not send device command.'); }
  };
  return {phase,snapshot,error,pending,result,connect,disconnect,selectMode:(mode:ViewMode)=>send(mode),applyCat:(cat:CatId)=>send(cat),supported:Platform.OS==='web'};
}
