import { useRouter } from 'expo-router';
import { Cable, Laptop, Wifi, ArrowLeft, FlaskConical } from 'lucide-react-native';
import { View } from 'react-native';
import { useApp } from '../store/context';
import { Button, Card, PageHeader, Row, Txt, Status } from '../components/ui';

export default function Connection() {
  const { colors, device, enterDemo, leaveDemo } = useApp();
  const router=useRouter();
  return <>
    <PageHeader title="Connect MeowPod" subtitle="Simulator development connection"/>
    <Card>
      <Row><Wifi color={colors.accent} size={24}/><Txt kind="heading">Gateway</Txt></Row>
      <Status label="Not connected" tone="muted"/>
      <Txt tone="muted" kind="small">The WebSocket gateway will connect this app to Wokwi through the existing MeowLink serial protocol. Real connection setup will be enabled after integration.</Txt>
      <View style={{padding:16,backgroundColor:colors.elevated,borderRadius:14,gap:15}}>
        <Row><Laptop color={colors.accent} size={22}/><Txt kind="label">Companion app</Txt></Row>
        <Row><Wifi color={colors.secondary} size={22}/><Txt kind="small" tone="muted">Local WebSocket gateway (planned)</Txt></Row>
        <Row><Cable color={colors.secondary} size={22}/><Txt kind="label">Wokwi · RFC2217 port 4000</Txt></Row>
      </View>
      <Button label={device.demo?'Stop local demo':'Try local demo'} icon={FlaskConical} onPress={device.demo?leaveDemo:()=>{enterDemo();router.navigate('/');}}/>
    </Card>
    <Button label="Back to settings" icon={ArrowLeft} variant="ghost" onPress={()=>router.navigate('/settings')}/>
  </>;
}
