import { ACCESS_TEXT } from '../services/phone';
import { useRouter } from 'expo-router';
import { View, useWindowDimensions } from 'react-native';
import { Music2, AudioLines, Radio, ArrowUpRight, FlaskConical } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Card, PageHeader, Row, Txt, Button, Status, Divider } from '../components/ui';
import { PROVIDER_LABELS } from '../services/gateway';
import { Artwork, Progress } from '../components/preview';

export default function Music() {
  const { device, colors, enterDemo, selectMode, gateway } = useApp();
  const router=useRouter();
  const { width } = useWindowDimensions();
  const two=width>=1080;
  const m=device.media;
  const phone=device.demo?null:gateway.phone;
  const live=gateway.snapshot;
  const linked=!!live?.device.connected;
  const transfer=live?.device.artwork;
  const transferLabel=phone?.ble==='sharing'?'Metadata only over Bluetooth':linked?live.device.displayed?'Display event received':transfer==='cached'?'Cached on Pod':transfer==='verified'?'Verified on Pod':transfer==='transferring'?'Transferring…':transfer==='missing'?'No cover supplied':'Awaiting ACK':'Not connected';
  return <>
    <PageHeader title="Music" subtitle="Your current track, mirrored without playback controls." right={<Status label={device.demo?'Demo media':phone?'Android media':gateway.phase==='connected'?'Windows media':'No source'} tone={device.demo?'accent':'muted'}/>}/>
    <View style={{flexDirection:two?'row':'column',gap:16}}>
      <Card style={{flex:two?1.1:undefined,gap:20}}>
        <View style={{maxWidth:410,width:'100%',alignSelf:'center'}}><Artwork media={m}/></View>
        <View style={{gap:5}}>
          <Row style={{justifyContent:'space-between',alignItems:'flex-start'}}>
            <Txt kind="title" style={{flex:1}}>{m?.title ?? 'Nothing playing'}</Txt>
            {m && <View style={{padding:8,backgroundColor:colors.accentMuted,borderRadius:10}}><AudioLines color={colors.accent} size={21}/></View>}
          </Row>
          <Txt tone="muted">{m?.artist ?? 'Track information will appear here.'}</Txt>
          {m && <Row style={{justifyContent:'space-between'}}><Status label={m.playing?'Playing':'Paused'} tone={m.playing?'success':'muted'}/><Txt kind="small" tone="muted">{device.demo?'Spotify · sample':phone?.player || PROVIDER_LABELS[m.provider]}</Txt></Row>}
        </View>
        <Progress media={m}/>
        {live&&live.sourceStatus!=='active'&&<Txt kind="small" tone="muted">{live.sourceStatus==='waiting'?'Waiting for an active Windows session. Previous track retained if available.':'Windows media temporarily unavailable; last known track shown.'}</Txt>}
        {m?.duration === null && <Txt tone="muted" kind="small">The source has not supplied a duration.</Txt>}
      </Card>
      <View style={{flex:two?1:undefined,gap:16}}>
        <Card>
          <Row><Radio size={21} color={colors.accent}/><Txt kind="heading">Synchronization</Txt></Row>
          <Divider/>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Media source</Txt><Txt kind="label">{device.demo?'Local sample':phone?'Android media session':live?'Windows GSMTC':'Unavailable'}</Txt></Row>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Metadata</Txt><Status label={m?device.demo?'Sample loaded':live?.device.metadataAck?'Track ACK received':'Source track received':'No track'} tone={m?'accent':'muted'}/></Row>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Artwork</Txt><Txt kind="label">{m?.artwork==='sample'?'Sample cover':m?.artwork==='live'?'Source cover ready':m?'Unavailable':'No artwork'}</Txt></Row>
          <Row style={{justifyContent:'space-between',flexWrap:'wrap'}}><Txt tone="muted" kind="small">Device transfer</Txt><Txt kind="label">{transferLabel}</Txt></Row>
          <Divider/>
          {device.demo ? <Button label="Preview on MeowPod" icon={Music2} onPress={()=>{selectMode('music');router.navigate('/');}}/> : linked ? <Button label="Show music on Pod" icon={Music2} busy={gateway.pending==='music'} disabled={!!gateway.pending} onPress={()=>selectMode('music')}/> : phone ? <Button label="Music access & pairing" onPress={()=>router.navigate('/connection')}/> : gateway.phase==='disconnected' ? <Button label="Try music demo" icon={FlaskConical} onPress={enterDemo}/> : null}
          {gateway.result!==''&&<Txt kind="small" tone="muted">{gateway.result}</Txt>}
          <Txt tone="muted" kind="small">Music playback stays in your original player.</Txt>
        </Card>
        <Card>
          <Txt kind="heading">Media source</Txt>
          <Txt tone="muted" kind="small">{gateway.phone?ACCESS_TEXT[gateway.phone.access]:'Windows media detection uses the local gateway.'}</Txt>
          <Button label={gateway.phone?"Manage access":"Connection settings"} icon={ArrowUpRight} variant="secondary" onPress={()=>router.navigate('/connection')}/>
        </Card>
      </View>
    </View>
  </>;
}
