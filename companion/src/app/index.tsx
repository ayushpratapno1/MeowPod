import { useRouter } from 'expo-router';
import { View, useWindowDimensions } from 'react-native';
import { Cat, Music2, Cpu, FlaskConical, ArrowRight, ImagePlus, Radio, CircleHelp } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Card, PageHeader, Row, Txt, Button, Status, Choice, Divider } from '../components/ui';
import { Artwork, PodPreview, Progress } from '../components/preview';

export default function Home() {
  const { device, colors, enterDemo, leaveDemo, selectMode } = useApp();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const two = width >= 1080;
  return <>
    <PageHeader title="My MeowPod" subtitle={device.demo ? 'Explore display behavior locally.' : 'Connect your Pod to mirror your music.'}/>
    <View style={{flexDirection:two?'row':'column',gap:16,alignItems:two?'stretch':undefined}}>
      <Card style={{flex:two?1.2:undefined,gap:width<600?14:20}}>
        <Row style={{justifyContent:'space-between',alignItems:'flex-start'}}>
          <View style={{gap:5,flex:1}}><Txt kind="heading">Device</Txt><Status label={device.demo?'Demo preview only':'Not connected'} tone={device.demo?'accent':'muted'}/></View>
          <View style={{padding:10,borderRadius:12,backgroundColor:colors.accentMuted}}><Cpu color={colors.accent} size={22}/></View>
        </Row>
        <PodPreview width={width<600?156:222}/>
        <Divider/>
        <View style={{gap:7}}>
          <Row style={{justifyContent:'space-between'}}><Txt kind="small" tone="muted">Connection</Txt><Txt kind="label">{device.demo?'Local demo':'None'}</Txt></Row>
          <Row style={{justifyContent:'space-between'}}><Txt kind="small" tone="muted">Firmware baseline</Txt><Txt kind="label">V0.7</Txt></Row>
        </View>
        <Button label={device.demo?'Exit demo':'Set up connection'} icon={device.demo?undefined:ArrowRight} onPress={device.demo?leaveDemo:()=>router.navigate('/connection')}/>
        {!device.demo && <Button label="Try the demo" icon={FlaskConical} variant="secondary" onPress={enterDemo}/>}
      </Card>
      <View style={{flex:two?1:undefined,gap:16}}>
        <Card>
          <Txt kind="heading">Display mode</Txt>
          <View accessibilityRole="radiogroup" accessibilityLabel="Display mode" style={{flexDirection:'row',gap:10}}>
            <Choice label="Cats" icon={Cat} selected={device.mode==='cats'} disabled={!device.demo} onPress={()=>selectMode('cats')}/>
            <Choice label="Music" icon={Music2} selected={device.mode==='music'} disabled={!device.demo} onPress={()=>selectMode('music')}/>
          </View>
          <Txt kind="small" tone="muted">{device.demo?'Changes the local preview, not a connected Pod.':'Available after a device connection. Try the demo to preview modes.'}</Txt>
        </Card>
        <Card>
          <Row style={{justifyContent:'space-between'}}><Txt kind="heading">Now playing</Txt><Radio size={19} color={colors.secondary}/></Row>
          <Row style={{alignItems:'center'}}>
            <View style={{width:72}}><Artwork media={device.media}/></View>
            <View style={{flex:1,gap:4}}>
              <Txt kind="label" numberOfLines={2}>{device.media?.title ?? 'No active media'}</Txt>
              <Txt kind="small" tone="muted" numberOfLines={2}>{device.media?.artist ?? 'Connect or start the demo'}</Txt>
            </View>
          </Row>
          {device.media && <Progress media={device.media}/>}
          <Button label="View music" variant="secondary" icon={ArrowRight} onPress={()=>router.navigate('/music')}/>
        </Card>
        <Card>
          <Row><View style={{padding:11,borderRadius:12,backgroundColor:colors.accentMuted}}><ImagePlus color={colors.accent} size={24}/></View>
            <View style={{flex:1,gap:3}}><Txt kind="heading">Make it yours</Txt><Txt tone="muted" kind="small">Explore your three cat animations.</Txt></View>
          </Row>
          <Button label="Customize" variant="ghost" onPress={()=>router.navigate('/customize')} icon={ArrowRight}/>
        </Card>
      </View>
    </View>
    {!device.demo&&<Row><CircleHelp size={17} color={colors.secondary}/><Txt tone="muted" kind="small" style={{flex:1}}>This preview does not pair with hardware yet. Simulator integration is the next development step.</Txt></Row>}
  </>;
}
