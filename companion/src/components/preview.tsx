import { useEffect, useState } from 'react';
import { Image } from 'expo-image';
import { View, StyleSheet, useWindowDimensions } from 'react-native';
import { Cat, Music2 } from 'lucide-react-native';
import Svg, { Path, Circle, Line } from 'react-native-svg';
import { useApp } from '../store/context';
import { fraction, timeLabel } from '../services/demo';
import type { CatId, MediaSnapshot } from '../types/model';
import { Txt, Row } from './ui';

export const CATS = [
  { id: 'scuba', name: 'Scuba Cat', gif: require('../../assets/cats/scuba.gif'), still: require('../../assets/cats/scuba_still.png') },
  { id: 'banana', name: 'Banana Cat', gif: require('../../assets/cats/banana.gif'), still: require('../../assets/cats/banana_still.png') },
  { id: 'happy', name: 'Happy Dance', gif: require('../../assets/cats/happy.gif'), still: require('../../assets/cats/happy_still.png') },
] as const;
const cover = require('../../assets/demo-cover.jpg');
export function CatArt({ id, animated = true }: { id: CatId; animated?: boolean }) {
  const { motion } = useApp();
  const cat = CATS.find(c => c.id === id) ?? CATS[0];
  return <Image source={motion && animated ? cat.gif : cat.still} contentFit="contain" placeholder={cat.still} placeholderContentFit="contain" style={{width:'100%', height:'100%'}} accessibilityLabel={cat.name} recyclingKey={cat.id} />;
}
export function Artwork({ media }: { media: MediaSnapshot | null }) {
  const { colors } = useApp();
  return <View style={{ width:'100%', aspectRatio:1, borderRadius:16, overflow:'hidden', backgroundColor:colors.elevated, justifyContent:'center', alignItems:'center' }}>
    {media?.artwork === 'sample' ? <Image source={cover} style={StyleSheet.absoluteFill} contentFit="cover" accessibilityLabel="Sample Iraaday album art" /> : media?.artwork === 'live' && media.cover ? <Image source={{uri:media.cover}} recyclingKey={media.cover} style={StyleSheet.absoluteFill} contentFit="cover" accessibilityLabel="Current album artwork"/> : <Music2 size={54} color={colors.secondary} />}
  </View>;
}

export function Progress({ media, compact = false }: { media: MediaSnapshot | null; compact?: boolean }) {
  const { colors, motion } = useApp();
  const known = media?.duration != null && media.duration > 0;
  const ratio = fraction(media);
  const { width: screen } = useWindowDimensions();
  const w = 240, x0 = 6, x1 = w-6, x = x0+(x1-x0)*ratio, center = 12;
  // Fixed phase based on sample elapsed time, no separate animation timer.
  const wave = !!(motion && media?.playing && known && ratio > 0);
  const [phase, setPhase] = useState(0);
  useEffect(() => {
    if (!wave) return;
    const start = Date.now();
    const timer = setInterval(() => setPhase(((Date.now()-start)/1000*2.1) % (2*Math.PI)),40);
    return () => clearInterval(timer);
  }, [wave]);
  let d = `M ${x0} ${center}`;
  if (wave) {
    for (let p=x0+1; p<x; p+=2) {
      const taper = Math.min(1,(p-x0)/8,(x-p)/8);
      const y=center+Math.sin((p-x0)*.36-phase)*3.2*taper;
      d += ` L ${p.toFixed(1)} ${y.toFixed(1)}`;
    }
  }
  d += ` L ${x.toFixed(1)} ${center}`;
  return <View accessibilityLabel={`Elapsed ${timeLabel(media?.position ?? null)}, duration ${timeLabel(media?.duration ?? null)}`} style={{ gap:4 }}>
    <Svg width="100%" height={compact ? 14 : screen < 420 ? 25 : 29} viewBox="0 0 240 24" preserveAspectRatio="none">
      <Line x1={known ? x : x0} x2={x1} y1={center} y2={center} stroke={colors.border} strokeWidth="2" strokeLinecap="round"/>
      {known && <><Path d={d} stroke={colors.accent} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" fill="none"/><Circle cx={x} cy={center} r="3.5" fill={colors.accent}/></>}
    </Svg>
    <Row style={{justifyContent:'space-between'}}>
      <Txt kind="small" tone="muted" style={compact ? {fontSize:10} : undefined}>{timeLabel(media?.position ?? null)}</Txt>
      <Txt kind="small" tone="muted" style={compact ? {fontSize:10} : undefined}>{timeLabel(media?.duration ?? null)}</Txt>
    </Row>
  </View>;
}
export function PodPreview({ width = 216 }: { width?: number }) {
  const { device, colors, gateway } = useApp();
  const photo = gateway.phone?.confirmedPhoto;
  const music = device.mode === 'music';
  const linked = gateway.snapshot?.device.connected;
  return <View accessible accessibilityLabel="Illustrative MeowPod display preview, not a live screenshot" style={{alignItems:'center', gap:10}}>
    <View style={{ width, alignItems:'center' }}>
      <View style={{width:30,height:13,borderWidth:4,borderColor:'#55555F',borderRadius:10,marginBottom:-1}}/>
      <View style={{width:'100%', aspectRatio:240/280, backgroundColor:'#31313C',borderRadius:30,padding:9,borderWidth:1,borderColor:'#545461'}}>
        <View style={{flex:1,borderRadius:22,overflow:'hidden',backgroundColor:music?'#171520':'#181831',justifyContent:'center',alignItems:'center'}}>
          {!device.demo && gateway.snapshot?.device.imageVisible ? (
            photo ? <Image source={{uri:photo.preview}} contentFit="contain" cachePolicy="none"
              recyclingKey={photo.id} accessibilityLabel="Photo showing on Pod"
              style={[StyleSheet.absoluteFill,{backgroundColor:'black'}]}/>
              : <Txt style={{color:"#fff"}}>Image on Pod</Txt>
          ) : music ? <View style={{width:'100%',padding:13,gap:4}}>
            <View style={{width:'68%',alignSelf:'center'}}><Artwork media={device.media}/></View>
            <Txt kind="label" style={{color:'#FFF',fontSize:13,textAlign:'center'}} numberOfLines={1}>{device.media?.title ?? 'No session'}</Txt>
            <Txt kind="small" style={{color:'#BCB9CB',fontSize:10,textAlign:'center'}} numberOfLines={1}>{device.media?.artist ?? 'Waiting for media'}</Txt>
            <Progress media={device.media} compact/>
          </View> : <View style={{width:'79%',height:'79%'}}><CatArt id={device.demo ? device.cat : gateway.snapshot?.device.cat ?? device.cat} animated={device.demo}/></View>}
        </View>
        <View style={{width:32,height:3,borderRadius:2,backgroundColor:'#71717A',position:'absolute',bottom:3,alignSelf:'center'}}/>
      </View>
    </View>
    <Row style={{gap:5}}><Cat size={14} color={colors.secondary}/><Txt kind="small" tone="muted">{device.demo ? 'Demo display preview' : linked ? gateway.snapshot?.device.cat ? 'Device state · illustrative' : device.mode ? 'Last acknowledged mode · illustrative' : 'Actual Pod mode unknown · illustrative' : 'Illustrative preview'}</Txt></Row>
  </View>;
}
