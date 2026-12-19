import { useRouter } from 'expo-router';
import { View, useWindowDimensions } from 'react-native';
import { Music2, AudioLines, Radio, ArrowUpRight, FlaskConical } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Card, PageHeader, Row, Txt, Button, Status, Divider } from '../components/ui';
import { Artwork, Progress } from '../components/preview';

export default function Music() {
  const { device, colors, enterDemo, selectMode } = useApp();
  const router=useRouter();
  const { width } = useWindowDimensions();
  const two=width>=1080;
  const m=device.media;
  return <>
    <PageHeader title="Music" subtitle="Your current track, mirrored without playback controls." right={<Status label={device.demo?'Demo media': 'No source'} tone={device.demo?'accent':'muted'}/>}/>
    <View style={{flexDirection:two?'row':'column',gap:16}}>
      <Card style={{flex:two?1.1:undefined,gap:20}}>
        <View style={{maxWidth:410,width:'100%',alignSelf:'center'}}><Artwork media={m}/></View>
        <View style={{gap:5}}>
          <Row style={{justifyContent:'space-between',alignItems:'flex-start'}}>
            <Txt kind="title" style={{flex:1}}>{m?.title ?? 'Nothing playing'}</Txt>
            {m && <View style={{padding:8,backgroundColor:colors.accentMuted,borderRadius:10}}><AudioLines color={colors.accent} size={21}/></View>}
          </Row>
          <Txt tone="muted">{m?.artist ?? 'Track information will appear here.'}</Txt>
          {m && <Row style={{justifyContent:'space-between'}}><Status label={m.playing?'Playing':'Paused'} tone={m.playing?'success':'muted'}/><Txt kind="small" tone="muted">Spotify · sample</Txt></Row>}
        </View>
        <Progress media={m}/>
        {m?.duration === null && <Txt tone="muted" kind="small">The source has not supplied a duration.</Txt>}
      </Card>
      <View style={{flex:two?1:undefined,gap:16}}>
        <Card>
          <Row><Radio size={21} color={colors.accent}/><Txt kind="heading">Synchronization</Txt></Row>
          <Divider/>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Media source</Txt><Txt kind="label">{device.demo?'Local sample':'Unavailable'}</Txt></Row>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Metadata</Txt><Status label={m?'Sample loaded':'No track'} tone={m?'accent':'muted'}/></Row>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Artwork</Txt><Txt kind="label">{m?.artwork==='sample'?'Sample cover':m?'Unavailable':'No artwork'}</Txt></Row>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Device transfer</Txt><Txt kind="label">Not connected</Txt></Row>
          <Divider/>
          {device.demo ? <Button label="Preview on MeowPod" icon={Music2} onPress={()=>{selectMode('music');router.navigate('/');}}/> : <Button label="Try music demo" icon={FlaskConical} onPress={enterDemo}/>}
          <Txt tone="muted" kind="small">Music playback stays in your original player.</Txt>
        </Card>
        <Card>
          <Txt kind="heading">Media source</Txt>
          <Txt tone="muted" kind="small">Windows media detection will be connected through the local gateway in the next step. Android music access will follow in V0.8.1.</Txt>
          <Button label="Connection settings" icon={ArrowUpRight} variant="secondary" onPress={()=>router.navigate('/connection')}/>
        </Card>
      </View>
    </View>
  </>;
}
