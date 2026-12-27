import { discardPhoto } from "../services/useGateway";
import { useEffect, useState } from 'react';
import { Alert, Image, Platform, View } from 'react-native';
import { ImagePlus } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Button, Card, Row, Txt } from './ui';

type Frame = {id:string; pixels:string; preview:string};

export function PhotoCard() {
  const { gateway, colors, device } = useApp();
  const { phone, pending } = gateway;
  const pod = gateway.snapshot?.device;
  const [frame, setFrame] = useState<Frame | null>(null);
  useEffect(() => () => {
    if (frame) discardPhoto(frame.id);
  }, [frame]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const sending = pending === 'upload' || pending === 'cancelling';
  const available = phone?.pickPhoto && Platform.OS === 'android' && Number(Platform.Version) >= 28;
  const locked = !!pending || busy;

  async function pick(adjust = false) {
    if (!phone?.pickPhoto) return;
    setBusy(true);
    setError('');
    try {
      const value = adjust && frame ? await phone.adjustPhoto(frame.id) : await phone.pickPhoto();
      if (value) setFrame(JSON.parse(value));
    } catch {
      setError(adjust ? 'Unable to reopen this photo. Choose it again.' : 'Choose a still JPEG or PNG up to 24 MP and 32 MiB.');
    } finally {
      setBusy(false);
    }
  }

  return <Card>
    <Row><ImagePlus size={24} color={colors.accent}/><Txt kind="heading">Custom image</Txt></Row>
    <Txt tone="muted" kind="small">One temporary photo. Clearing it or restarting the Pod removes it.</Txt>
    {!available || !phone ? <Txt kind="small">Use the updated Android app on Android 9 or later.</Txt> : <>
      {frame && <>
        <Image accessibilityLabel="Local photo preview" source={{uri:frame.preview}}
          style={{width:'100%', maxWidth:240, aspectRatio:120/140, alignSelf:'center', backgroundColor:'black'}}/>
        <Button label="Adjust framing" variant="secondary" disabled={locked} onPress={()=>pick(true)}/>
        <Txt kind="small" tone="muted">Local preview · 120 × 140 · Upload to change the Pod.</Txt>
      </>}
      {!frame && <Txt kind="small" tone="muted">Choose a photo, then pinch to zoom and drag to frame it.</Txt>}
      <Button variant="secondary" icon={ImagePlus} label={frame?'Choose another photo':'Choose photo'} busy={busy} disabled={locked} onPress={()=>pick()}/>
      {frame && <Button variant="ghost" label="Discard preview" disabled={locked} onPress={()=>setFrame(null)}/>}
      {!!error && <Txt tone="warning" kind="small">{error}</Txt>}
      {sending ? <>
        <Txt kind="label">{pending==='cancelling'?'Cancelling…':phone.percent===100?'Waiting for display…':'Uploading · '+phone.percent+'%'}</Txt>
        <View style={{backgroundColor:colors.border,height:6,borderRadius:3}}>
          <View style={{backgroundColor:colors.accent,height:6,borderRadius:3,width: (phone.percent+'%') as `${number}%`}}/>
        </View>
        <Button label="Cancel upload" disabled={pending==='cancelling'||phone.percent===100} onPress={()=>phone.photo('cancel')}/>
      </> : device.demo || !pod?.connected ? <Txt kind="small">Exit demo and connect a Pod to upload.</Txt>
        : !pod.canPhoto ? <Txt kind="small">Update the laptop relay and color firmware for photos.</Txt> : <>
          {frame && <Button label={pod.hasPhoto?'Replace photo on Pod':'Upload to Pod'} disabled={locked}
            onPress={()=>phone.photo('upload',frame.pixels)}/>}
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
