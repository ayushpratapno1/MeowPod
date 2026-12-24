import { useState } from 'react';
import { Alert, Image, Platform, View } from 'react-native';
import { ImagePlus } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Button, Card, Choice, Row, Txt } from './ui';

type Frames = Record<'fit' | 'fill', {pixels:string; preview:string}>;

export function PhotoCard() {
  const { gateway, colors, device } = useApp();
  const { phone, pending } = gateway;
  const pod = gateway.snapshot?.device;
  const [frames, setFrames] = useState<Frames | null>(null);
  const [style, setStyle] = useState<keyof Frames>('fit');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const sending = pending === 'upload' || pending === 'cancelling';
  const available = phone?.pickPhoto && Platform.OS === 'android' && Number(Platform.Version) >= 28;
  const locked = !!pending || busy;

  async function pick() {
    if (!phone?.pickPhoto) return;
    setBusy(true);
    setError('');
    try {
      const value = await phone.pickPhoto();
      if (value) setFrames(JSON.parse(value));
    } catch {
      setError('Choose a still JPEG or PNG up to 24 MP and 32 MiB.');
    } finally {
      setBusy(false);
    }
  }

  return <Card>
    <Row><ImagePlus size={24} color={colors.accent}/><Txt kind="heading">Custom image</Txt></Row>
    <Txt tone="muted" kind="small">One temporary photo. Clearing it or restarting the Pod removes it.</Txt>
    {!available || !phone ? <Txt kind="small">Use the updated Android app on Android 9 or later.</Txt> : <>
      {frames && <>
        <Image accessibilityLabel="Local photo preview" source={{uri:frames[style].preview}}
          style={{width:'100%', maxWidth:240, aspectRatio:120/140, alignSelf:'center', backgroundColor:'black'}}/>
        <View accessibilityRole="radiogroup" accessibilityLabel="Photo framing" style={{flexDirection:'row',gap:10}}>
          <Choice label="Fit" selected={style==='fit'} disabled={locked} onPress={()=>setStyle('fit')}/>
          <Choice label="Fill" selected={style==='fill'} disabled={locked} onPress={()=>setStyle('fill')}/>
        </View>
        <Txt kind="small" tone="muted">{style==='fit'?'Full photo with black borders as needed.':'Center crop to fill the screen.'} Local preview · 120 × 140</Txt>
      </>}
      <Button variant="secondary" icon={ImagePlus} label={frames?'Choose another photo':'Choose photo'} busy={busy} disabled={locked} onPress={pick}/>
      {frames && <Button variant="ghost" label="Discard preview" disabled={locked} onPress={()=>setFrames(null)}/>}
      {!!error && <Txt tone="warning" kind="small">{error}</Txt>}
      {sending ? <>
        <Txt kind="label">{pending==='cancelling'?'Cancelling…':phone.percent===100?'Waiting for display…':'Uploading · '+phone.percent+'%'}</Txt>
        <View style={{backgroundColor:colors.border,height:6,borderRadius:3}}>
          <View style={{backgroundColor:colors.accent,height:6,borderRadius:3,width: (phone.percent+'%') as `${number}%`}}/>
        </View>
        <Button label="Cancel upload" disabled={pending==='cancelling'||phone.percent===100} onPress={()=>phone.photo('cancel')}/>
      </> : device.demo || !pod?.connected ? <Txt kind="small">Exit demo and connect a Pod to upload.</Txt>
        : !pod.canPhoto ? <Txt kind="small">Update the laptop relay and color firmware for photos.</Txt> : <>
          {frames && <Button label={pod.hasPhoto?'Replace photo on Pod':'Upload to Pod'} disabled={locked}
            onPress={()=>phone.photo('upload',frames[style].pixels)}/>}
          {pod.hasPhoto && <>
            <Button variant="secondary" label={pod.imageVisible?'Image on display':'Show image'} disabled={locked || pod.imageVisible} onPress={()=>phone.photo('show')}/>
            <Button variant="ghost" label="Clear photo from Pod" disabled={locked} onPress={()=>Alert.alert('Clear photo from Pod?', 'You can upload it again.', [
              {text:'Keep',style:'cancel'}, {text:'Clear',style:'destructive',onPress:()=>phone.photo('clear')},
            ])}/>
          </>}
        </>}
      {!!gateway.result && <Txt tone="muted" kind="small">{gateway.result}</Txt>}
      {!!gateway.error && <Txt tone="warning" kind="small">{gateway.error}</Txt>}
    </>}
  </Card>;
}
