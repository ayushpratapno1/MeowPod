import { useApp } from '../store/context';
import { Row, Txt } from './ui';

export function Versions({compact=false}:{compact?:boolean}) {
  const {gateway}=useApp();
  const pod=gateway.snapshot?.device;
  const firmware=pod?.connected ? pod.firmware ?? 'Not reported' : 'Disconnected';
  const label = (value?:string) => value && /^\d+\.\d+\.\d+(?: · \d+)?$/.test(value) ? value+' · Stable' : value;
  const rows=[['Firmware',label(firmware) ?? firmware]];
  if (!compact) {
    if (gateway.phone) rows.unshift(['Android app',label(gateway.phone.appVersion) || 'Unavailable']);
    rows.push(['MeowLink',pod?.connected ? pod.protocol ?? 'Not reported' : 'Disconnected']);
    if (gateway.phone) rows.push(['Laptop relay',gateway.phone.ble?'Not in use':gateway.phase==='connected' ? label(pod?.relayVersion) ?? 'Not reported' : 'Disconnected']);
  }
  return <>{rows.map(([label,value])=><Row key={label} style={{justifyContent:'space-between',flexWrap:'wrap'}}>
    <Txt tone="muted" kind="small">{label}</Txt><Txt kind="label">{value}</Txt>
  </Row>)}</>;
}
