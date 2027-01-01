import { useEffect, useReducer } from 'react';
import { Modal, ScrollView, View } from 'react-native';
import { Bluetooth, FlaskConical, Music2 } from 'lucide-react-native';
import { useApp } from '../store/context';
import type { BleStage } from '../services/phone';
import { initialPractice, practiceStep, samplePin, samplePins } from '../services/pairingPractice';
import { Button, Card, Row, Status, Txt } from './ui';

const steps: Record<BleStage, [number, string]> = {
  scanning: [1, 'Find the Pod'],
  connecting: [1, 'Connect to the Pod'],
  pairing: [2, 'Verify the PIN'],
  confirm: [3, 'Review sharing'],
  sharing: [4, 'Music sharing'],
};

export function PairingProgress({ stage }: { stage: BleStage }) {
  const { colors } = useApp();
  const [number, title] = steps[stage];
  return <View accessibilityLiveRegion="polite" style={{ gap:8 }}>
    <Txt kind="label" tone="accent">{number} of 4 · {title}</Txt>
    <Row style={{ gap:6 }}>
      {[1,2,3,4].map(i => <View key={i} style={{
        flex:1, height:5, borderRadius:3, backgroundColor:i <= number ? colors.accent : colors.border,
      }}/>)}
    </Row>
  </View>;
}

// Unmounting the modal cancels pending transitions and discards the entire exercise.
export function PairingPractice({ close }: { close: () => void }) {
  const { colors } = useApp();
  const [state, send] = useReducer(practiceStep, initialPractice);
  const { step, attempt } = state;
  useEffect(() => {
    if (step !== 'scanning' && step !== 'connecting' && step !== 'confirm') return;
    const timer = setTimeout(() => send({ type:'advance', from:step, attempt }),
      step === 'confirm' ? 60000 : 1000);
    return () => clearTimeout(timer);
  }, [step, attempt]);

  const ready = step === 'ready' || step === 'missing' || step === 'ended' || step === 'lost';
  return <Modal visible onRequestClose={close} animationType="none">
    <ScrollView style={{ backgroundColor:colors.elevated }}
      contentContainerStyle={{ flexGrow:1, justifyContent:'center', paddingHorizontal:18, paddingVertical:48 }}>
      <Card>
        <Row>
          <FlaskConical size={22} color={colors.accent}/>
          <Txt kind="heading" style={{ flexShrink:1 }}>Pairing practice</Txt>
        </Row>
        <Txt kind="small" tone="muted">Simulation only. Bluetooth stays untouched and no music is shared.</Txt>
        {ready ? <>
          {step === 'ready' && <Txt>Try connecting to a sample MeowPod or see what happens when no Pod is nearby.</Txt>}
          {step === 'missing' && <Status tone="warning" label="No sample Pod found. On real hardware, check Bluetooth and power, then retry."/>}
          {step === 'lost' && <Status tone="warning" label="Sample link lost. Reconnect and verify a new PIN."/>}
          {step === 'ended' && <Status label="Practice session ended. Sharing is off."/>}
          <Button icon={Bluetooth} label={step === 'ready' ? 'Start practice scan' : 'Try again'}
            onPress={()=>send({type:'start'})}/>
          <Button variant="secondary" label="Simulate no Pod nearby" onPress={()=>send({type:'start',missing:true})}/>
        </> : <>
          <PairingProgress stage={step}/>
          {step === 'scanning' && <Status label="Simulating discovery…"/>}
          {step === 'connecting' && <Status label="Found one sample MeowPod"/>}
          {step === 'pairing' && <>
            <View style={{padding:14, gap:4, backgroundColor:colors.elevated, borderRadius:12}}>
              <Txt kind="small" tone="muted">Sample USB monitor · PIN</Txt>
              <Txt kind="title" style={{letterSpacing:4}}>{samplePin(state)}</Txt>
            </View>
            <Txt kind="small">Choose the matching PIN. With a real Pod, enter its PIN in Android’s pairing prompt.</Txt>
            {samplePins.map(value => <Button key={value} label={value} variant="secondary"
              onPress={()=>send({type:'pin',value})}/>)}
            {state.wrongPin && <Txt tone="warning" kind="small">PIN mismatch. Check the sample monitor and try again.</Txt>}
          </>}
          {step === 'confirm' && <>
            <Status label="Sample PIN matched · sharing off" tone="success"/>
            <Txt kind="small">A real connection would share the track title, artist and playback state until disconnected.</Txt>
            <Button label="Simulate sharing" onPress={()=>send({type:'share'})}/>
          </>}
          {step === 'sharing' ? <>
            <Status label="Sample Pod · simulated connection" tone="success"/>
            <Row><Music2 color={colors.accent} size={20}/><Txt kind="label" style={{flexShrink:1}}>Moonlit Paws · Demo track</Txt></Row>
            <Button label="Disconnect sample Pod" onPress={()=>send({type:'disconnect'})}/>
            <Button label="Simulate link loss" variant="secondary" onPress={()=>send({type:'drop'})}/>
          </> : <Button label="Cancel attempt" variant="secondary" onPress={()=>send({type:'cancel'})}/>}
        </>}
        <Button label="Exit practice" variant="ghost" onPress={close}/>
      </Card>
    </ScrollView>
  </Modal>;
}
