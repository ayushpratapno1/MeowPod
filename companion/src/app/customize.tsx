import { Pressable, View, useWindowDimensions } from 'react-native';
import { Check, ImagePlus, Cat, ArrowRight } from 'lucide-react-native';
import { useRouter } from 'expo-router';
import { useApp } from '../store/context';
import { Card, PageHeader, Row, Txt, Button } from '../components/ui';
import { CATS, CatArt } from '../components/preview';

export default function Customize() {
  const { colors, device, selectCat, motion, selectMode } = useApp();
  const { width } = useWindowDimensions();
  const router = useRouter();
  const wide=width>=1080;
  const selected=CATS.find(c=>c.id===device.cat)??CATS[0];
  return <>
    <PageHeader title="Customize" subtitle="Choose a local preview of your favorite cat."/>
    <View style={{flexDirection:wide?'row':'column',gap:16}}>
      <Card style={{flex:wide?1:undefined,gap:18}}>
        <Row><Cat size={23} color={colors.accent}/><Txt kind="heading">{selected.name}</Txt></Row>
        <View style={{backgroundColor:'#181831',borderRadius:18,width:'100%',maxWidth:320,alignSelf:'center',aspectRatio:240/280,padding:24}}>
          <CatArt id={selected.id}/>
        </View>
        <Txt tone="muted" kind="small">{motion?'Local preview with original firmware sprite timing.':'Still preview because reduced motion is enabled.'}</Txt>
        {device.demo && <Button label="View in demo display" icon={ArrowRight} onPress={()=>{selectMode('cats');router.navigate('/');}}/>}
      </Card>
      <View style={{flex:wide?1.1:undefined,gap:16}}>
        <Card>
          <Txt kind="heading">Built-in cats</Txt>
          {CATS.map(cat=>{
            const active=cat.id===device.cat;
            return <Pressable key={cat.id} accessibilityRole="radio" accessibilityLabel={`Preview ${cat.name}`} accessibilityState={{checked:active}} aria-checked={active} onPress={()=>selectCat(cat.id)} style={({pressed})=>({flexDirection:'row',gap:13,alignItems:'center',padding:10,minHeight:78,borderRadius:14,borderWidth:1,borderColor:active?colors.accent:colors.border,backgroundColor:active?colors.accentMuted:colors.surface,opacity:pressed?.8:1})}>
              <View style={{width:58,height:58,borderRadius:9,overflow:'hidden',backgroundColor:'#181831'}}><CatArt id={cat.id} animated={false}/></View>
              <Txt kind="label" style={{flex:1}}>{cat.name}</Txt>{active&&<Check size={22} color={colors.accent}/>}
            </Pressable>;
          })}
          <Txt kind="small" tone="muted">Remote cat selection is planned for V0.8.2. This changes only your app preview.</Txt>
        </Card>
        <Card>
          <Row><View style={{padding:12,borderRadius:12,backgroundColor:colors.accentMuted}}><ImagePlus size={24} color={colors.accent}/></View><View style={{flex:1,gap:4}}><Txt kind="heading">Custom image</Txt><Txt kind="small" tone="muted">Display one still photo on your Pod.</Txt></View></Row>
          <Txt kind="small" tone="muted">Image upload and Image mode arrive in V0.8.2. Mobile GIF upload is not planned.</Txt>
        </Card>
      </View>
    </View>
  </>;
}
