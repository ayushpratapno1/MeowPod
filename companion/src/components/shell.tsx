import { useEffect, useRef, type ReactNode, type ComponentRef } from 'react';
import { Pressable, ScrollView, View, useWindowDimensions, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { usePathname, useRouter, type Href } from 'expo-router';
import { Cat, House, Music2, Palette, Settings, WifiOff, Wifi, FlaskConical } from 'lucide-react-native';
import { useApp } from '../store/context';
import { Row, Txt, Status } from './ui';

const tabs = [
  { href: '/', label: 'Home', icon: House },
  { href: '/music', label: 'Music', icon: Music2 },
  { href: '/customize', label: 'Customize', icon: Palette },
  { href: '/settings', label: 'Settings', icon: Settings },
] as const;

export function Shell({ children }: { children: ReactNode }) {
  const { colors, device, gateway } = useApp();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const linked=!!gateway.snapshot?.device.connected;
  const status=device.demo?'Demo · no device':linked?'Pod connected':gateway.phase==='connected'?'Gateway only':gateway.phase==='connecting'?'Connecting…':gateway.phase==='retrying'?'Reconnecting…':gateway.phone?'Phone only':'Disconnected';
  const router = useRouter();
  const pathname = usePathname();
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);
  useEffect(() => { scroll.current?.scrollTo({y:0, animated:false}); }, [pathname]);
  const current = pathname.startsWith('/settings') || pathname === '/connection' || pathname === '/diagnostics' ? '/settings' : pathname;
  const nav = <View accessibilityRole="tablist" style={{ flexDirection:wide?'column':'row', gap:wide?6:2, padding:wide?14:7, backgroundColor:colors.surface, borderColor:colors.border, ...(wide?{}:{borderTopWidth:1}) }}>
    {tabs.map(({href,label,icon:Icon}) => {
      const active = current === href;
      return <Pressable key={href} accessibilityRole="tab" accessibilityLabel={label} accessibilityState={{selected:active}} aria-selected={active} onPress={() => router.navigate(href as Href)}
        style={({pressed}) => [{ minHeight:54, flex:wide?undefined:1, flexDirection:wide?'row':'column', alignItems:'center', justifyContent:wide?'flex-start':'center', gap:wide?12:3, paddingHorizontal:wide?14:2, borderRadius:12, backgroundColor:active?colors.accentMuted:'transparent', opacity:pressed?.75:1 }]}>
        <Icon size={22} color={active?colors.accent:colors.secondary}/><Txt kind={wide?'label':'small'} tone={active?'accent':'muted'} style={wide?undefined:{fontSize:11}}>{label}</Txt>
      </Pressable>;
    })}
  </View>;
  return <SafeAreaView edges={['top','bottom','left','right']} style={{flex:1,backgroundColor:colors.background}}>
    <View style={{flex:1, flexDirection:wide?'row':'column'}}>
      {wide && <View style={{ width:230, backgroundColor:colors.surface, borderRightWidth:1, borderColor:colors.border }}>
        <Row style={{paddingHorizontal:24,paddingTop:28,paddingBottom:28}}>
          <View style={{backgroundColor:colors.accentMuted,padding:8,borderRadius:11}}><Cat size={26} color={colors.accent}/></View>
          <Txt kind="heading">MeowPod</Txt>
        </Row>
        {nav}
        <View style={{flex:1}}/>
        <View style={{padding:22,gap:9}}>
          <Status tone={device.demo?'accent':linked?'success':'muted'} label={device.demo?'Demo active':linked?'Pod connected':gateway.phase==='connected'?'Waiting for Pod':'Pod disconnected'}/>
          <Txt kind="small" tone="muted">Companion · V0.8.1 beta</Txt>
        </View>
      </View>}
      <View style={{flex:1,minWidth:0}}>
        <View style={{height:wide?68:60,paddingHorizontal:wide?28:18, flexDirection:'row',alignItems:'center',justifyContent:'space-between',borderBottomWidth:StyleSheet.hairlineWidth,borderColor:colors.border,backgroundColor:colors.background}}>
          <Row style={{gap:9}}>
            {!wide && <Cat size={25} color={colors.accent}/>}
            <Txt kind={wide?'label':'heading'}>{wide?'Companion':'MeowPod'}</Txt>
          </Row>
          <Row style={{gap:6}}>
            {device.demo ? <FlaskConical color={colors.accent} size={17}/> : linked ? <Wifi color={colors.success} size={17}/> : <WifiOff color={colors.secondary} size={17}/>}
            <Txt kind="small" tone={device.demo?'accent':linked?'success':'muted'}>{status}</Txt>
          </Row>
        </View>
        <ScrollView ref={scroll} keyboardShouldPersistTaps="handled" contentContainerStyle={{flexGrow:1,paddingHorizontal:wide?32:16,paddingTop:wide?30:22,paddingBottom:32}}>
          <View style={{width:'100%',maxWidth:1120,alignSelf:'center',gap:22}}>
            {children}
          </View>
        </ScrollView>
      </View>
      {!wide&&nav}
    </View>
  </SafeAreaView>;
}
