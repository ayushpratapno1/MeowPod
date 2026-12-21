import { useRouter } from 'expo-router';
import { View } from 'react-native';
import { Wifi, Activity, Moon, Sun, Monitor, ArrowRight } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Card, Txt, Button, Row, PageHeader, Choice, Divider, Status, Toggle } from '../components/ui';

export default function Settings() {
  const { device, preferences, updatePreferences, colors, persistenceError, enterDemo, leaveDemo, gateway } = useApp();
  const router=useRouter();
  return <>
    <PageHeader title="Settings" subtitle="Manage the companion and your preferences."/>
    <Card>
      <Row><Wifi color={colors.accent} size={22}/><Txt kind="heading">Connection</Txt></Row>
      <Status label={device.demo?'Demo active — no device':gateway.snapshot?.device.connected?'MeowLink verified':gateway.phase==='connected'?'Gateway connected':gateway.phase==='retrying'?'Reconnecting…':'Disconnected'} tone={device.demo?'accent':gateway.snapshot?.device.connected?'success':'muted'}/>
      <Button label={gateway.phone?'Music access & pairing':'Connection setup'} variant="secondary" icon={ArrowRight} onPress={()=>router.navigate('/connection')}/>
      <Divider/>
      <Row>
        <View style={{flex:1,gap:4}}><Txt kind="label">Automatic reconnect</Txt><Txt kind="small" tone="muted">{gateway.phone?'Reconnect to the paired laptop while sharing is enabled.':'Retry a lost browser-gateway connection while this tab stays open.'}</Txt></View>
        <Toggle label="Automatic reconnect preference" value={preferences.autoReconnect} onChange={v=>updatePreferences({autoReconnect:v})}/>
      </Row>
    </Card>
    <Card>
      <Txt kind="heading">Appearance</Txt>
      <View accessibilityRole="radiogroup" accessibilityLabel="Theme" style={{flexDirection:'row',gap:8,flexWrap:'wrap'}}>
        <Choice icon={Moon} label="Dark" selected={preferences.theme==='dark'} onPress={()=>updatePreferences({theme:'dark'})}/>
        <Choice icon={Sun} label="Light" selected={preferences.theme==='light'} onPress={()=>updatePreferences({theme:'light'})}/>
        <Choice icon={Monitor} label="System" selected={preferences.theme==='system'} onPress={()=>updatePreferences({theme:'system'})}/>
      </View>
      <Divider/>
      <Row>
        <View style={{flex:1,gap:4}}><Txt kind="label">Reduce motion</Txt><Txt tone="muted" kind="small">Use still cat previews and a static progress line. System accessibility preferences also apply.</Txt></View>
        <Toggle label="Reduce motion" value={preferences.reduceMotion} onChange={v=>updatePreferences({reduceMotion:v})}/>
      </Row>
      {persistenceError && <Txt tone="warning" kind="small">Preferences could not be read or saved locally.</Txt>}
    </Card>
    <Card>
      <Txt kind="heading">About & diagnostics</Txt>
      <Row style={{justifyContent:'space-between'}}><Txt tone="muted" kind="small">App version</Txt><Txt kind="label">0.8.1 · beta</Txt></Row>
      <Row style={{justifyContent:'space-between'}}><Txt tone="muted" kind="small">Firmware baseline</Txt><Txt kind="label">V0.7 (baseline only)</Txt></Row>
      <Divider/>
      <Button label="Diagnostics" icon={Activity} variant="secondary" onPress={()=>router.navigate('/diagnostics')}/>
      {gateway.phase==='disconnected'&&<Button label={device.demo?'Exit demo':'Start demo'} variant="ghost" onPress={device.demo?leaveDemo:enterDemo}/>}
    </Card>
  </>;
}
