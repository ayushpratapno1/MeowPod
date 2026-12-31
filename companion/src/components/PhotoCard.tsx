import { discardPhoto } from "../services/useGateway";
import { useEffect, useState } from 'react';
import { Image } from 'expo-image';
import { Alert, Platform, View } from 'react-native';
import { ImagePlus } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Button, Card, Row, Txt } from './ui';

import { matchesPod, type PhotoFrame } from '../services/phone';

function PhotoPreview({photo, label}: {photo:PhotoFrame; label:string}) {
  return <View style={{width:'100%',maxWidth:240,alignSelf:'center',gap:6}}>
    <Image source={{uri:photo.preview}} contentFit="contain" recyclingKey={photo.id}
      cachePolicy="none" accessibilityLabel={label}
      style={{width:'100%',aspectRatio:120/140,backgroundColor:'black'}}/>
    <Txt kind="small" tone="muted">{label}</Txt>
  </View>;
}

export function PhotoCard() {
  const { gateway, colors, device } = useApp();
  const { phone, pending } = gateway;
  const pod = gateway.snapshot?.device;
  const [frame, setFrame] = useState<PhotoFrame | null>(null);
  useEffect(() => () => {
    if (frame) discardPhoto(frame.id);
  }, [frame]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const sending = pending === 'upload' || pending === 'cancelling';
  const available = phone?.pickPhoto && Platform.OS === 'android' && Number(Platform.Version) >= 28;
  const confirmed = device.demo ? null : phone?.confirmedPhoto;
  const unchanged = matchesPod(frame, confirmed);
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
      {confirmed && <PhotoPreview photo={confirmed}
        label={pod?.imageVisible?'Showing on Pod':'Saved on Pod until restart'}/>}
      {frame && !unchanged && <PhotoPreview photo={frame} label="Local preview · Not uploaded"/>}
      {frame && <Button label="Adjust framing" variant="secondary" disabled={locked} onPress={()=>pick(true)}/>}
      {!frame && !confirmed && <Txt kind="small" tone="muted">Choose a photo, then pinch to zoom and drag to frame it.</Txt>}
      <Button variant="secondary" icon={ImagePlus} label={frame || confirmed?'Choose another photo':'Choose photo'} busy={busy} disabled={locked} onPress={()=>pick()}/>
      {frame && !unchanged && <Button variant="ghost" label="Discard preview" disabled={locked} onPress={()=>setFrame(null)}/>}
      {!!error && <Txt tone="warning" kind="small">{error}</Txt>}
      {sending ? <>
        <Txt kind="label">{pending==='cancelling'?'Cancelling…':phone.percent===100?'Waiting for display…':'Uploading · '+phone.percent+'%'}</Txt>
        <View style={{backgroundColor:colors.border,height:6,borderRadius:3}}>
          <View style={{backgroundColor:colors.accent,height:6,borderRadius:3,width: (phone.percent+'%') as `${number}%`}}/>
        </View>
        <Button label="Cancel upload" disabled={pending==='cancelling'||phone.percent===100} onPress={()=>phone.photo('cancel')}/>
      </> : device.demo || !pod?.connected ? <Txt kind="small">Exit demo and connect a Pod to upload.</Txt>
        : !pod.canPhoto ? <Txt kind="small">{phone?.ble?'Disconnect Bluetooth and pair by QR to upload photos.':'Update the laptop relay and color firmware for photos.'}</Txt> : <>
          {frame && <Button label={unchanged?'Already on Pod':pod.hasPhoto?'Replace photo on Pod':'Upload to Pod'} disabled={locked || unchanged}
            onPress={()=>phone.photo('upload',frame.id)}/>}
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
