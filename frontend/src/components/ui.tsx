import { type PropsWithChildren, type ReactNode, useEffect } from 'react';
import { ActivityIndicator, Pressable, type PressableProps, type StyleProp, StyleSheet, Text as RNText, type TextProps, View, type ViewStyle } from 'react-native';
import Animated, { useAnimatedStyle, useReducedMotion, useSharedValue, withRepeat, withSpring, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { haptic } from '@/lib/feedback';
import { COLUMN, font, radius, softShadow, space, type Theme, useTheme } from '@/theme';
import { type FeatherName, Icon } from './icon';

const VARIANTS = {
  display: { fontFamily: font.bold, fontSize: 28, lineHeight: 34, letterSpacing: -0.5 },
  title: { fontFamily: font.semibold, fontSize: 20, lineHeight: 26, letterSpacing: -0.2 },
  heading: { fontFamily: font.semibold, fontSize: 16, lineHeight: 22 },
  body: { fontFamily: font.regular, fontSize: 16, lineHeight: 23 },
  label: { fontFamily: font.medium, fontSize: 15, lineHeight: 20 },
  small: { fontFamily: font.regular, fontSize: 14, lineHeight: 19 },
} as const;
type Tone = 'ink' | 'ink2' | 'ink3' | 'accentInk' | 'danger' | 'warn' | 'onAccent';

export function Text({ v = 'body', tone = 'ink', center, style, ...p }: TextProps & { v?: keyof typeof VARIANTS; tone?: Tone; center?: boolean }) {
  const t = useTheme();
  return <RNText maxFontSizeMultiplier={1.5} {...p} style={[VARIANTS[v], { color: t[tone] }, center && { textAlign: 'center' }, style]} />;
}

const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

/** Нажатие слегка «продавливает» элемент — общая микроанимация всех кнопок. */
export function Press({ style, onPress, quiet, children, ...p }: Omit<PressableProps, 'style' | 'children'> & PropsWithChildren<{ style?: StyleProp<ViewStyle>; quiet?: boolean }>) {
  const s = useSharedValue(1);
  const a = useAnimatedStyle(() => ({ transform: [{ scale: s.get() }] }));
  return (
    <AnimatedPressable
      accessibilityRole="button"
      {...p}
      onPressIn={() => { s.set(withTiming(0.97, { duration: 90 })); }}
      onPressOut={() => { s.set(withSpring(1, { damping: 18, stiffness: 320 })); }}
      onPress={(e) => { if (!quiet) haptic.tap(); onPress?.(e); }}
      style={[style, p.disabled && { opacity: 0.45 }, a]}>
      {children}
    </AnimatedPressable>
  );
}

export function Button({ title, icon, kind = 'primary', loading, disabled, onPress, style }: {
  title: string; icon?: FeatherName; kind?: 'primary' | 'secondary' | 'ghost' | 'danger'; loading?: boolean; disabled?: boolean; onPress: () => void; style?: StyleProp<ViewStyle>;
}) {
  const t = useTheme();
  const [bg, fg] = { primary: [t.accent, t.onAccent], secondary: [t.accentSoft, t.accentInk], ghost: ['transparent', t.accentInk], danger: [t.dangerSoft, t.danger] }[kind];
  return (
    <Press onPress={onPress} disabled={disabled || loading} accessibilityLabel={title} accessibilityState={{ disabled: !!(disabled || loading), busy: !!loading }} style={[styles.button, { backgroundColor: bg }, style]}>
      {loading ? <ActivityIndicator color={fg} /> : icon ? <Icon name={icon} size={19} color={fg} /> : null}
      <RNText numberOfLines={1} maxFontSizeMultiplier={1.3} style={[VARIANTS.heading, { color: fg }]}>{title}</RNText>
    </Press>
  );
}

export function IconButton({ name, label, onPress, color, bg, size = 22, disabled }: { name: FeatherName; label: string; onPress: () => void; color?: string; bg?: string; size?: number; disabled?: boolean }) {
  const t = useTheme();
  return (
    <Press onPress={onPress} disabled={disabled} accessibilityLabel={label} hitSlop={4} style={[styles.iconButton, bg ? { backgroundColor: bg } : null]}>
      <Icon name={name} size={size} color={color ?? t.ink} />
    </Press>
  );
}

export function Card({ children, style }: PropsWithChildren<{ style?: StyleProp<ViewStyle> }>) {
  const t = useTheme();
  return <View style={[{ backgroundColor: t.surface, borderRadius: radius.l, padding: space.l }, softShadow(t), style]}>{children}</View>;
}

export function Chip({ title, active, onPress, icon }: { title: string; active?: boolean; onPress: () => void; icon?: FeatherName }) {
  const t = useTheme();
  const fg = active ? t.onAccent : t.ink2;
  return (
    <Press onPress={onPress} accessibilityState={{ selected: !!active }} style={[styles.chip, { backgroundColor: active ? t.accent : t.surface, borderColor: active ? t.accent : t.line }]}>
      {icon ? <Icon name={icon} size={15} color={fg} /> : null}
      <RNText maxFontSizeMultiplier={1.3} style={[VARIANTS.label, { color: fg }]}>{title}</RNText>
    </Press>
  );
}

/** Каркас экрана: безопасные отступы и колонка ограниченной ширины на больших экранах. */
export function Screen({ children, edges = 'both', style }: PropsWithChildren<{ edges?: 'both' | 'top'; style?: StyleProp<ViewStyle> }>) {
  const t = useTheme(), i = useSafeAreaInsets();
  return (
    <View style={{ flex: 1, backgroundColor: t.bg, paddingTop: i.top, paddingBottom: edges === 'both' ? i.bottom : 0 }}>
      <View style={[styles.column, style]}>{children}</View>
    </View>
  );
}

export function Header({ title, onBack, right, back = 'arrow-left' }: { title?: string; onBack?: () => void; right?: ReactNode; back?: 'arrow-left' | 'x' }) {
  return (
    <View style={styles.header}>
      <View style={styles.side}>{onBack ? <IconButton name={back} label={back === 'x' ? 'Закрыть' : 'Назад'} onPress={onBack} /> : null}</View>
      <Text v="heading" numberOfLines={1} accessibilityRole="header" style={{ flexShrink: 1 }}>{title}</Text>
      <View style={[styles.side, { justifyContent: 'flex-end' }]}>{right}</View>
    </View>
  );
}

export function Notice({ children, tone = 'warn', icon = 'alert-circle' }: PropsWithChildren<{ tone?: 'warn' | 'danger' | 'accent'; icon?: FeatherName }>) {
  const t = useTheme();
  const [bg, fg] = { warn: [t.warnSoft, t.warn], danger: [t.dangerSoft, t.danger], accent: [t.accentSoft, t.accentInk] }[tone];
  return (
    <View accessibilityLiveRegion="polite" style={[styles.notice, { backgroundColor: bg }]}>
      <View style={{ paddingTop: 1 }}><Icon name={icon} size={18} color={fg} /></View>
      {typeof children === 'string' ? <RNText style={[VARIANTS.small, { color: fg, flex: 1 }]}>{children}</RNText> : <View style={{ flex: 1 }}>{children}</View>}
    </View>
  );
}

export function Empty({ icon, title, text, action }: { icon: FeatherName; title: string; text: string; action?: ReactNode }) {
  const t = useTheme();
  return (
    <View style={styles.empty}>
      <View style={[styles.emptyIcon, { backgroundColor: t.accentSoft }]}><Icon name={icon} size={26} color={t.accentInk} /></View>
      <Text v="title" center>{title}</Text>
      <Text tone="ink2" center style={{ maxWidth: 320 }}>{text}</Text>
      {action ? <View style={{ marginTop: space.s }}>{action}</View> : null}
    </View>
  );
}

export function Skeleton({ width = '100%', height = 16, style }: { width?: ViewStyle['width']; height?: number; style?: StyleProp<ViewStyle> }) {
  const t = useTheme(), still = useReducedMotion();
  const o = useSharedValue(1);
  useEffect(() => { if (!still) o.set(withRepeat(withTiming(0.45, { duration: 800 }), -1, true)); }, [o, still]);
  const a = useAnimatedStyle(() => ({ opacity: o.get() }));
  return <Animated.View style={[{ width, height, borderRadius: 8, backgroundColor: t.sunken }, style, a]} />;
}

export const inputStyle = (t: Theme) => ({ ...VARIANTS.body, lineHeight: undefined, color: t.ink, backgroundColor: t.surface, borderWidth: 1, borderColor: t.line, borderRadius: radius.m, paddingHorizontal: 14, paddingVertical: 13, minHeight: 50 });

const styles = StyleSheet.create({
  button: { minHeight: 52, borderRadius: radius.m, paddingHorizontal: 20, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 9 },
  iconButton: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  chip: { minHeight: 40, paddingHorizontal: 14, borderRadius: radius.pill, borderWidth: 1, flexDirection: 'row', alignItems: 'center', gap: 6 },
  column: { flex: 1, width: '100%', maxWidth: COLUMN, alignSelf: 'center' },
  header: { height: 56, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: space.s },
  side: { minWidth: 92, flexDirection: 'row' },
  notice: { flexDirection: 'row', gap: 10, borderRadius: radius.m, padding: space.m },
  empty: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', padding: space.xxl, gap: space.s },
  emptyIcon: { width: 60, height: 60, borderRadius: 30, alignItems: 'center', justifyContent: 'center', marginBottom: space.s },
});
