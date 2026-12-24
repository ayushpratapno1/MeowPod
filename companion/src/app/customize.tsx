import { Pressable, View, useWindowDimensions } from 'react-native';
import { Check, Heart, ImagePlus, Cat, ArrowRight } from 'lucide-react-native';
import { useRouter } from 'expo-router';
import { useApp } from '../store/context';
import { Card, PageHeader, Row, Txt, Button } from '../components/ui';
import { CATS, CatArt } from '../components/preview';

export default function Customize() {
  const { colors, device, selectCat, motion, selectMode, gateway, preferences, updatePreferences } = useApp();
  const { width } = useWindowDimensions();
  const router = useRouter();
  const wide=width>=1080;
  const selected=CATS.find(c=>c.id===device.cat)??CATS[0];
  const pod = gateway.snapshot?.device;
  const chosen = CATS.find(c => c.id === pod?.cat);
  const applied = chosen?.id === selected.id;
  const favorite = preferences.favoriteCat === selected.id;
  const sending = CATS.find(c => c.id === gateway.pending);
  return <>
    <PageHeader title="Customize" subtitle="Preview a cat, then choose which one your Pod uses."/>
    <View style={{flexDirection:wide?'row':'column',gap:16}}>
      <Card style={{flex:wide?1:undefined,gap:18}}>
        <Row><Cat size={23} color={colors.accent}/><Txt kind="heading">{selected.name}</Txt></Row>
        <View style={{backgroundColor:'#181831',borderRadius:18,width:'100%',maxWidth:320,alignSelf:'center',aspectRatio:240/280,padding:24}}>
          <CatArt id={selected.id}/>
        </View>
        <Txt tone="muted" kind="small">{motion?'Local preview with original firmware sprite timing.':'Still preview because reduced motion is enabled.'}</Txt>
        {!device.demo && <>
          <Button icon={Heart} variant="secondary" label={favorite?'Remove favorite':'Save as favorite'}
            onPress={()=>updatePreferences({favoriteCat:favorite?undefined:selected.id})}/>
          {pod?.canSetCat ? <>
            <Button icon={Cat} label={sending?'Applying '+sending.name:applied?'Selected on Pod':'Apply '+selected.name}
              disabled={!!gateway.pending || applied} busy={!!sending} onPress={()=>gateway.applyCat(selected.id)}/>
            <Txt kind="small" tone="muted">{pod.mode==='music'?'Music stays visible. Switch to Cats to see your selection.':'The Pod updates after you tap Apply.'}</Txt>
            {pod.mode==='music' && <Button variant="secondary" label="Show Cats" disabled={!!gateway.pending} onPress={()=>selectMode('cats')}/>}
          </> : <Txt kind="small" tone="muted">{pod?.connected?'Update the relay and firmware to enable cat selection.':'Connect your Pod to apply a cat.'}</Txt>}
          {!!gateway.result && <Txt kind="small" tone="muted">{gateway.result}</Txt>}
          {!!gateway.error && <Txt kind="small" tone="muted">{gateway.error}</Txt>}
        </>}
        {device.demo && <Button label="View in demo display" icon={ArrowRight} onPress={()=>{selectMode('cats');router.navigate('/');}}/>}
      </Card>
      <View style={{flex:wide?1.1:undefined,gap:16}}>
        <Card>
          <Txt kind="heading">Built-in cats</Txt>
          {CATS.map(cat=>{
            const active=cat.id===device.cat;
            return <Pressable key={cat.id} accessibilityRole="radio" accessibilityLabel={`Preview ${cat.name}`} accessibilityState={{checked:active}} aria-checked={active} onPress={()=>selectCat(cat.id)} style={({pressed})=>({flexDirection:'row',gap:13,alignItems:'center',padding:10,minHeight:78,borderRadius:14,borderWidth:1,borderColor:active?colors.accent:colors.border,backgroundColor:active?colors.accentMuted:colors.surface,opacity:pressed?.8:1})}>
              <View style={{width:58,height:58,borderRadius:9,overflow:'hidden',backgroundColor:'#181831'}}><CatArt id={cat.id} animated={false}/></View>
              <View style={{flex:1,gap:3}}>
                <Txt kind="label">{cat.name}</Txt>
                {!device.demo && chosen?.id===cat.id && <Txt kind="small" tone="muted">Selected on Pod</Txt>}
              </View>
              {!device.demo && preferences.favoriteCat===cat.id && <Heart size={17} color={colors.accent}/>}{active&&<Check size={22} color={colors.accent}/>}
            </Pressable>;
          })}
          <Txt kind="small" tone="muted">Tap a cat to preview it. Favorites stay in this app and never apply automatically.</Txt>
        </Card>
        <Card>
          <Row><View style={{padding:12,borderRadius:12,backgroundColor:colors.accentMuted}}><ImagePlus size={24} color={colors.accent}/></View><View style={{flex:1,gap:4}}><Txt kind="heading">Custom image</Txt><Txt kind="small" tone="muted">Display one still photo on your Pod.</Txt></View></Row>
          <Txt kind="small" tone="muted">Image upload and Image mode arrive in V0.8.2. Mobile GIF upload is not planned.</Txt>
        </Card>
      </View>
    </View>
  </>;
}
