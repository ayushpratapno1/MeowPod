import { Versions } from '../components/Versions';
import { useRouter } from 'expo-router';
import { View, Pressable } from 'react-native';
import { ArrowLeft, Check, FlaskConical } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Button, Card, PageHeader, Row, Txt, Status } from '../components/ui';
import type { Scenario } from '../types/model';

const scenarios: {id:Scenario;label:string}[] = [
  {id:'playing',label:'Playing'}, {id:'paused',label:'Paused'},
  {id:'no-session',label:'No active session'}, {id:'no-cover',label:'Artwork unavailable'},
  {id:'unknown-duration',label:'Duration unavailable'},
];

export default function Diagnostics() {
  const { colors, device, enterDemo, setScenario, gateway } = useApp();
  const router=useRouter();
  return <>
    <PageHeader title="Diagnostics" subtitle="Gateway, device and local preview diagnostics."/>
    <Card>
      <Txt kind="heading">Connection status</Txt>
      <Status label={`Gateway: ${gateway.phase}`}/>
      <Status label={gateway.snapshot?.device.connected?'MeowLink handshake verified':'MeowLink not connected'} tone={gateway.snapshot?.device.connected?'success':'muted'}/>
      <Versions/>
      {gateway.snapshot&&<>
        <Txt kind="small">Artwork window: {gateway.snapshot.device.window??'—'}</Txt>
        <Txt kind="small">Pod mode: {gateway.snapshot.device.imageVisible?'Image':gateway.snapshot.device.mode??'Unknown'}</Txt>
        <Txt kind="small">Artwork: {gateway.snapshot.device.artwork}</Txt>
        <Txt kind="small" tone="muted">{gateway.snapshot.device.error}</Txt>
      </>}
      {gateway.error!==''&&<Txt kind="small" tone="warning">{gateway.error}</Txt>}
    </Card>
    <Card>
      <Row><FlaskConical color={colors.accent} size={23}/><Txt kind="heading">Demo scenarios</Txt></Row>
      <Txt kind="small" tone="muted">These scenarios use sample data. They do not control your music or any device.</Txt>
      {!device.demo?<Button label="Start demo" disabled={gateway.phase!=='disconnected'} onPress={enterDemo}/>:<View style={{gap:9}}>
        {scenarios.map(s=><Pressable key={s.id} accessibilityRole="radio" accessibilityState={{checked:device.scenario===s.id}} aria-checked={device.scenario===s.id} onPress={()=>setScenario(s.id)} style={({pressed})=>({flexDirection:'row',alignItems:'center',minHeight:50,padding:12,borderWidth:1,borderColor:device.scenario===s.id?colors.accent:colors.border,backgroundColor:device.scenario===s.id?colors.accentMuted:colors.surface,borderRadius:12,opacity:pressed?.75:1})}>
          <Txt kind="label" style={{flex:1}}>{s.label}</Txt>{device.scenario===s.id&&<Check size={19} color={colors.accent}/>}
        </Pressable>)}
        <Button label="Inspect music" variant="secondary" onPress={()=>router.navigate('/music')}/>
      </View>}
    </Card>
    <Button label="Back to settings" icon={ArrowLeft} variant="ghost" onPress={()=>router.navigate('/settings')}/>
  </>;
}
