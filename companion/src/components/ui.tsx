import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type StyleProp, type TextStyle, type ViewStyle } from 'react-native';
import { useApp } from '../store/context';
import type { LucideIcon } from 'lucide-react-native';

type Tone = 'normal' | 'muted' | 'accent' | 'success' | 'warning' | 'danger';
type Kind = 'body' | 'small' | 'label' | 'heading' | 'title' | 'display';
export function Txt({ children, tone = 'normal', kind = 'body', style, numberOfLines }: { children: ReactNode; tone?: Tone; kind?: Kind; style?: StyleProp<TextStyle>; numberOfLines?: number }) {
  const { colors } = useApp();
  const color = tone === 'muted' ? colors.secondary : tone === 'normal' ? colors.text : colors[tone];
  const sizes = { body: 16, small: 13, label: 14, heading: 19, title: 28, display: 34 };
  const weight = kind === 'title' || kind === 'display' ? 'Inter_700Bold' : kind === 'heading' || kind === 'label' ? 'Inter_600SemiBold' : 'Inter_400Regular';
  return <Text numberOfLines={numberOfLines} style={[{ color, fontSize: sizes[kind], fontFamily: weight, lineHeight: Math.round(sizes[kind] * 1.38) }, style]}>{children}</Text>;
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const { colors } = useApp();
  return <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }, style]}>{children}</View>;
}
export function Section({ title, children }: { title: string; children: ReactNode }) {
  return <View style={{ gap: 10 }}><Txt kind="heading">{title}</Txt>{children}</View>;
}
export function Button({ label, onPress, icon: Icon, variant = 'primary', disabled = false, busy = false, style }: { label: string; onPress: () => void; icon?: LucideIcon; variant?: 'primary' | 'secondary' | 'ghost'; disabled?: boolean; busy?: boolean; style?: StyleProp<ViewStyle> }) {
  const { colors } = useApp();
  const filled = variant === 'primary';
  const color = filled ? colors.accentText : colors.accent;
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: disabled || busy, busy }} aria-disabled={disabled || busy} aria-busy={busy} disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.button, { backgroundColor: filled ? colors.accent : variant === 'secondary' ? colors.accentMuted : 'transparent', borderColor: variant === 'secondary' ? colors.border : 'transparent', opacity: disabled ? .48 : pressed ? .78 : 1 }, style]}>
    {busy ? <ActivityIndicator color={color} /> : Icon ? <Icon color={color} size={19} /> : null}
    <Txt kind="label" style={{ color, textAlign: 'center', flexShrink: 1 }}>{label}</Txt>
  </Pressable>;
}

export function Status({ label, tone = 'muted' }: { label: string; tone?: Tone }) {
  const { colors } = useApp();
  const color = tone === 'muted' ? colors.secondary : tone === 'normal' ? colors.text : colors[tone];
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 7, flexShrink: 1 }}>
    <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: color }} />
    <Txt kind="small" tone={tone} style={{ flexShrink: 1 }}>{label}</Txt>
  </View>;
}

export function Row({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[styles.row, style]}>{children}</View>;
}
export function Divider() { const { colors } = useApp(); return <View style={{ height: StyleSheet.hairlineWidth, backgroundColor: colors.border }} />; }
export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: string; right?: ReactNode }) {
  return <Row style={{ alignItems:'flex-start', justifyContent:'space-between', flexWrap:'wrap' }}>
    <View style={{ flex:1, minWidth: 170, gap: 4 }}>
      <Txt kind="display">{title}</Txt>
      {subtitle ? <Txt tone="muted" kind="small">{subtitle}</Txt> : null}
    </View>{right}
  </Row>;
}
export function Choice({ label, selected, onPress, icon: Icon, disabled }: { label: string; selected: boolean; onPress: () => void; icon?: LucideIcon; disabled?: boolean }) {
  const { colors } = useApp();
  return <Pressable accessibilityRole="radio" accessibilityLabel={label} accessibilityState={{ checked:selected, disabled: !!disabled }} aria-checked={selected} aria-disabled={!!disabled} disabled={disabled} onPress={onPress}
    style={({ pressed }) => [styles.choice, { backgroundColor: selected ? colors.accentMuted : colors.surface, borderColor: selected ? colors.accent : colors.border, opacity: disabled ? .48 : pressed ? .78 : 1 }]}>
    {Icon ? <Icon size={21} color={selected ? colors.accent : colors.secondary} /> : null}
    <Txt kind="label" tone={selected ? 'accent' : 'normal'} style={{textAlign:'center'}}>{label}</Txt>
  </Pressable>;
}
export function Toggle({ label, value, onChange }: { label: string; value: boolean; onChange: (value:boolean) => void }) {
  const { colors } = useApp();
  return <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{checked:value}} aria-checked={value} onPress={()=>onChange(!value)}
    style={({pressed})=>({minHeight:48,minWidth:52,justifyContent:'center',alignItems:'center',opacity:pressed?.75:1})}>
    <View style={{width:44,height:25,borderRadius:13,backgroundColor:value?colors.accent:colors.border,padding:3,alignItems:value?'flex-end':'flex-start',justifyContent:'center'}}>
      <View style={{width:19,height:19,borderRadius:10,backgroundColor:value?colors.accentText:colors.secondary}}/>
    </View>
  </Pressable>;
}
export const styles = StyleSheet.create({
  card: { borderRadius: 20, borderWidth: 1, padding: 20, gap: 16 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  button: { minHeight: 48, borderRadius: 12, paddingHorizontal: 14, paddingVertical: 11, borderWidth: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 9 },
  choice: { flex: 1, minWidth: 80, minHeight: 52, borderWidth: 1, borderRadius: 12, padding: 10, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 },
});
