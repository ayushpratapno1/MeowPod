import { useEffect, useRef, useState } from 'react';
import { parsePairing, scanRelay, type ScanResult } from '../services/pairing';
import { PairingPractice, PairingProgress } from './PairingPractice';
import { Bluetooth, FlaskConical, ScanLine } from 'lucide-react-native';
import { Alert, TextInput, Platform } from 'react-native';
import { useRouter } from 'expo-router';
import { useApp } from '../store/context';
import { ACCESS_TEXT } from '../services/phone';
import { Button, Card, PageHeader, Status, Txt } from './ui';

export function PhoneConnection() {
  const { colors, gateway, leaveDemo, device } = useApp();
  const [practice, setPractice] = useState(false);
  const [requesting, setRequesting] = useState<'permissions' | 'starting' | null>(null);
  const starting = useRef(false);
  const [code, setCode] = useState('');
  const scanActive = useRef(false);
  const [pending, setPending] = useState<Extract<ScanResult, {kind:'confirm'}> | null>(null);
  const [scanning,setScanning]=useState(false);
  const [issue,setIssue]=useState('');
  const router = useRouter();
  const phone = gateway.phone;
  // Android queues the scan on the media worker. Keep the controls locked until
  // the first scan snapshot arrives, with a fallback if the worker never starts.
  useEffect(() => {
    if (requesting !== 'starting') return;
    function release() {
      starting.current = false;
      setRequesting(null);
    }
    if (phone?.ble || phone?.phase !== 'disconnected') {
      release();
      return;
    }
    const timer = setTimeout(release, 2500);
    return () => clearTimeout(timer);
  }, [requesting, phone?.ble, phone?.phase]);
  if (!phone) return null;
  const granted = phone.access === 'active' || phone.access === 'idle';
  async function findPod() {
    if (starting.current || !phone?.scanBle || !granted || phone.phase !== 'disconnected') return;
    starting.current = true;
    setIssue('');
    setRequesting('permissions');
    if (await phone.scanBle()) {
      setRequesting('starting');
    } else {
      starting.current = false;
      setRequesting(null);
    }
  }
  function confirmManual() {
    const target=parsePairing(code,false);
    if (!target) {
      setIssue('Invalid pairing code. Use the code from the running MeowPod relay.');
      return;
    }
    setIssue('');
    Alert.alert('Pair with '+target.ip+'?', 'Share current music and artwork with this laptop, including in the background.', [
      {text:'Cancel',style:'cancel'},
      {text:'Pair and share',onPress:()=>{leaveDemo(); setCode(''); gateway.connect(target.code);}},
    ]);
  }
  async function scan() {
    if (starting.current || !phone?.scanPairing || scanActive.current || pending || !granted) return;
    scanActive.current = true;
    setIssue('');
    setScanning(true);
    const result = await scanRelay(phone.scanPairing);
    scanActive.current = false;
    setScanning(false);
    if (result.kind === 'confirm') {
      setPending(result);
    } else if (result.kind === 'invalid') {
      setIssue('Invalid QR code. Scan the code from the running MeowPod relay.');
    } else if (result.kind === 'cancelled') {
      setIssue('Scan cancelled. You can scan again or pair manually.');
    } else {
      setIssue('Scanner unavailable. Check Google Play services or use manual pairing.');
    }
  }
  const ble = phone.ble;
  const linked = phone.snapshot?.device.connected;
  return <>
    <PageHeader title="Music & pairing" subtitle="Listen on this phone, connect to a Pod or use the laptop relay."/>
    <Card>
      <Txt kind="heading">Android music</Txt>
      <Status label={ACCESS_TEXT[phone.access]} tone={granted ? 'success' : 'muted'}/>
      <Txt kind="small" tone="muted">Android notification access can expose all notifications. MeowPod uses it only to read media sessions, including while locked. It never controls playback. Turn access off in Android settings at any time.</Txt>
      <Button label={granted ? 'Manage notification access' : 'Open notification access'} disabled={!gateway.supported}
        onPress={()=>{leaveDemo(); phone.settings();}}/>
      {granted && <Button label={device.demo?'Exit demo and view music':'View music'} variant="secondary"
        onPress={()=>{leaveDemo(); router.navigate('/music');}}/>}
    </Card>
    {phone.scanBle && !pending && !scanning && (ble || phone.phase==='disconnected') && <Card>
      <Txt kind="heading">Direct Bluetooth · beta</Txt>
      {!ble ? <>
        <Txt kind="small">For a physical Pod, open the USB monitor for its PIN. Choose practice to try pairing without hardware.</Txt>
        {Number(Platform.Version)<31 && <Txt tone="muted" kind="small">Android requires location permission for nearby Bluetooth scans on this version.</Txt>}
        <Button icon={Bluetooth} label={requesting==='permissions'?'Checking permissions…':requesting?'Starting scan…':'Find my Pod'}
          disabled={!granted} busy={!!requesting} onPress={findPod}/>
        {!requesting && <Button icon={FlaskConical} label="Practice pairing" variant="secondary"
          onPress={()=>setPractice(true)}/>}
        {practice && !requesting && <PairingPractice close={()=>setPractice(false)}/>}
      </> : <>
        <PairingProgress stage={ble}/>
        <Status label={ble==='scanning'?'Searching for one Pod · 6 seconds…':ble==='connecting'?'Checking Bluetooth services…':ble==='pairing'?'Enter the USB monitor PIN in Android':ble==='confirm'?'MeowLink verified · sharing off':'Sharing over Bluetooth'} tone={linked?'success':'muted'}/>
        {ble==='confirm' && <Txt kind="small">Continue only if you paired using your Pod’s PIN. Share title, artist and playback state, including in the background, until disconnected.</Txt>}
        {ble==='confirm' && phone.session != null && <Button label="Share music" disabled={!granted} onPress={()=>{
          if (phone.session != null) { leaveDemo(); phone.approveBle(phone.session); }
        }}/>}
        {ble==='sharing' && <>
          <Txt kind="small">Use the laptop relay for cover art and custom photos.</Txt>
          <Button label="Open MeowPod" onPress={()=>router.navigate('/')}/>
        </>}
        <Button label={linked?'Disconnect Bluetooth':'Cancel'} variant="secondary" onPress={gateway.disconnect}/>
      </>}
    </Card>}
    {!!gateway.error && <Txt tone="warning" kind="small">{gateway.error}</Txt>}
    {!ble && !requesting && <Card>
      <Txt kind="heading">Wokwi over Wi-Fi · optional</Txt>
      <Status label={linked?'MeowLink verified':phone.phase==='connected'?'Laptop paired · waiting for MeowLink':phone.phase==='disconnected'?'Sharing off':phone.phase==='retrying'?'Reconnecting…':'Connecting…'} tone={linked?'success':'muted'}/>
      <Txt kind="small" tone="muted">Pair only with your own laptop on trusted Wi-Fi. While paired, current track details, player, progress and cover go to that laptop, even in the background. Disconnect to stop sharing.</Txt>
      {phone.phase !== 'disconnected' ? <Button label="Disconnect laptop" variant="secondary" onPress={gateway.disconnect}/> : pending ? <>
        <Txt kind="heading">Pair with {pending.ip}?</Txt>
        <Txt kind="small">Share current music and artwork with this laptop, including in the background.</Txt>
        <Button label="Pair and share" disabled={!granted} onPress={()=>{
          const approved = pending.approve();
          if (!approved) return;
          setPending(null);
          setCode('');
          leaveDemo();
          gateway.connect(approved);
        }}/>
        <Button label="Cancel" variant="secondary" onPress={()=>{pending.cancel(); setPending(null);}}/>
      </> : <>
        <Txt kind="small">Run tools/meowpod_phone.py on your laptop and scan its private QR code.</Txt>
        <Button icon={ScanLine} label="Scan QR code" busy={scanning} disabled={!granted || !phone.scanPairing} onPress={scan}/>
        {!!issue && <Txt tone="warning" kind="small">{issue}</Txt>}
        <Txt kind="small" tone="muted">Manual pairing · Start the relay with --manual and paste its private string below.</Txt>
        <TextInput accessibilityLabel="Laptop pairing string" placeholder="IP / certificate / code" value={code}
          autoCapitalize="none" autoCorrect={false} secureTextEntry autoComplete="off" maxLength={110}
          onChangeText={setCode} placeholderTextColor={colors.secondary}
          style={{color:colors.text, borderWidth:1, borderColor:colors.border, borderRadius:12, padding:12, minHeight:48}}/>
        <Button label="Pair and share music" variant="secondary" disabled={scanning || !granted || !code.trim()}
          onPress={confirmManual}/>
      </>}
      {phone.phase==='connected' && <Button label="Open MeowPod" onPress={()=>router.navigate('/')}/>}
    </Card>}
    <Button label="Back to settings" variant="ghost" onPress={()=>router.navigate('/settings')}/>
  </>;
}
