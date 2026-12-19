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
  const { colors, device, enterDemo, setScenario } = useApp();
  const router=useRouter();
  return <>
    <PageHeader title="Diagnostics" subtitle="Preview app states before gateway integration."/>
    <Card>
      <Txt kind="heading">Connection status</Txt>
      <Status label="Gateway disconnected"/><Status label="MeowLink handshake not attempted"/>
      <Txt kind="small" tone="muted">Link counters, ACKs and transfer metrics will appear only when real telemetry is available.</Txt>
    </Card>
    <Card>
      <Row><FlaskConical color={colors.accent} size={23}/><Txt kind="heading">Demo scenarios</Txt></Row>
      <Txt kind="small" tone="muted">These scenarios use sample data. They do not control your music or any device.</Txt>
      {!device.demo?<Button label="Start demo" onPress={enterDemo}/>:<View style={{gap:9}}>
        {scenarios.map(s=><Pressable key={s.id} accessibilityRole="radio" accessibilityState={{checked:device.scenario===s.id}} aria-checked={device.scenario===s.id} onPress={()=>setScenario(s.id)} style={({pressed})=>({flexDirection:'row',alignItems:'center',minHeight:50,padding:12,borderWidth:1,borderColor:device.scenario===s.id?colors.accent:colors.border,backgroundColor:device.scenario===s.id?colors.accentMuted:colors.surface,borderRadius:12,opacity:pressed?.75:1})}>
          <Txt kind="label" style={{flex:1}}>{s.label}</Txt>{device.scenario===s.id&&<Check size={19} color={colors.accent}/>}
        </Pressable>)}
        <Button label="Inspect music" variant="secondary" onPress={()=>router.navigate('/music')}/>
      </View>}
    </Card>
    <Button label="Back to settings" icon={ArrowLeft} variant="ghost" onPress={()=>router.navigate('/settings')}/>
  </>;
}
