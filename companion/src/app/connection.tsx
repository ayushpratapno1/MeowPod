import { PhoneConnection } from '../components/phoneConnection';
import { useState } from 'react';
import { useRouter } from 'expo-router';
import { Cable, Laptop, Wifi, ArrowLeft, FlaskConical } from 'lucide-react-native';
import { TextInput, View } from 'react-native';
import { useApp } from '../store/context';
import { Button, Card, PageHeader, Row, Txt, Status } from '../components/ui';

export default function Connection() {
  const { colors, device, gateway, enterDemo, leaveDemo } = useApp();
  const [code,setCode] = useState('');
  const router=useRouter();
  if (gateway.phone) return <PhoneConnection/>;
  const linked=gateway.snapshot?.device.connected;
  const connected=gateway.phase==='connected';
  const active=gateway.phase!=='disconnected';
  return <>
    <PageHeader title="Connect MeowPod" subtitle="Local simulator connection"/>
    <Card>
      <Row><Wifi color={colors.accent} size={24}/><Txt kind="heading">Gateway</Txt></Row>
      <Status label={connected?'Gateway connected':gateway.phase==='connecting'?'Connecting…':gateway.phase==='retrying'?'Reconnecting…':'Not connected'} tone={connected?'success':'muted'}/>
      <Status label={linked?'MeowLink handshake verified':connected?'Waiting for MeowLink':'MeowLink disconnected'} tone={linked?'success':'muted'}/>
      <View style={{padding:16,backgroundColor:colors.elevated,borderRadius:14,gap:15}}>
        <Row><Laptop color={colors.accent} size={22}/><Txt kind="label">Companion app</Txt></Row>
        <Row><Wifi color={colors.secondary} size={22}/><Txt kind="small" tone="muted">ws://127.0.0.1:8765</Txt></Row>
        <Row><Cable color={colors.secondary} size={22}/><Txt kind="label">Wokwi · RFC2217 port 4000</Txt></Row>
      </View>
      {!gateway.supported?<Txt tone="muted">This connection is for laptop web testing. Android transport comes later.</Txt>:active?
        <Button label="Disconnect gateway" variant="secondary" onPress={gateway.disconnect}/>:
        <>
          <Txt kind="small" tone="muted">Start Wokwi and the Python gateway from the project root. Stop any other serial bridge first.</Txt>
          <Txt kind="label">python tools/meowpod_gateway.py</Txt>
          <TextInput accessibilityLabel="Pairing code" placeholder="Paste pairing code" placeholderTextColor={colors.secondary} value={code} onChangeText={setCode} autoCapitalize="none" autoCorrect={false} secureTextEntry style={{borderWidth:1,borderColor:colors.border,borderRadius:12,minHeight:48,padding:12,color:colors.text,backgroundColor:colors.elevated}}/>
          <Button label="Connect gateway" disabled={!code.trim()} onPress={()=>{leaveDemo();gateway.connect(code);setCode('');}}/>
        </>}
      {gateway.error!==''&&<Txt kind="small" tone="warning">{gateway.error}</Txt>}
      {connected&&!linked&&<Txt kind="small" tone="muted">{gateway.snapshot?.device.error || 'Waiting for device handshake.'}</Txt>}
      {connected&&<Button label="Open MeowPod" onPress={()=>router.navigate('/')}/>}
      {!active&&<Button label={device.demo?'Stop local demo':'Try local demo'} icon={FlaskConical} variant="ghost" onPress={device.demo?leaveDemo:()=>{enterDemo();router.navigate('/');}}/>}
    </Card>
    <Button label="Back to settings" icon={ArrowLeft} variant="ghost" onPress={()=>router.navigate('/settings')}/>
  </>;
}
