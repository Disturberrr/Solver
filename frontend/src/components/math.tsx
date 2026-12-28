import { memo, useMemo, useState } from 'react';
import { ScrollView, View } from 'react-native';
import { SvgXml } from 'react-native-svg';

import { renderMath } from '@/lib/math';
import { useTheme } from '@/theme';
import { Text } from './ui';

interface Props { latex: string; size?: number; color?: string; inline?: boolean; center?: boolean; fallback?: string }

/** Формула. Слишком широкая сначала уменьшается до 72%, затем прокручивается вбок. */
export const MathView = memo(function MathView({ latex, size = 18, color, inline, center, fallback }: Props) {
  const t = useTheme();
  const [room, setRoom] = useState(0);
  const m = useMemo(() => renderMath(latex, !inline), [latex, inline]);
  const tint = color ?? t.ink;
  const xml = useMemo(() => m?.xml.replace(/currentColor/g, tint), [m, tint]);
  if (!m || !xml) return <Text center={center} style={{ fontSize: size, lineHeight: size * 1.4, color: tint }}>{fallback ?? latex}</Text>;

  const label = fallback ?? latex;
  if (inline) {
    return (
      <View accessible accessibilityLabel={label} style={{ marginHorizontal: 1 }}>
        <SvgXml xml={xml} width={m.width * size} height={m.height * size} />
      </View>
    );
  }
  const natural = m.width * size;
  const k = room && natural > room ? Math.max(0.72, room / natural) : 1;
  return (
    <View accessible accessibilityLabel={label} onLayout={(e) => setRoom(e.nativeEvent.layout.width)} style={{ alignSelf: 'stretch' }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} scrollEnabled={natural * k > room + 1} contentContainerStyle={{ flexGrow: 1, justifyContent: center ? 'center' : 'flex-start', paddingVertical: 2 }}>
        <SvgXml xml={xml} width={natural * k} height={m.height * size * k} />
      </ScrollView>
    </View>
  );
});

/** Текст с формулами внутри $…$. */
export const RichText = memo(function RichText({ children, tone = 'ink2' }: { children: string; tone?: 'ink' | 'ink2' | 'warn' }) {
  const t = useTheme();
  if (!children.includes('$')) return <Text tone={tone}>{children}</Text>;
  const parts = children.split('$');
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center' }}>
      {parts.flatMap((p, i) =>
        i % 2
          // знак препинания после формулы держим рядом с ней
          ? [<View key={i} style={{ flexDirection: 'row', alignItems: 'center' }}><MathView latex={p} inline size={17} color={t[tone]} /><Text tone={tone}>{/^[.,;:)!?]+/.exec(parts[i + 1] ?? '')?.[0] ?? ''}</Text></View>]
          : (i ? p.replace(/^[.,;:)!?]+/, '') : p).split(/(?<=\s)/).filter(Boolean).map((w, j) => <Text key={`${i}.${j}`} tone={tone} style={{ whiteSpace: 'pre' } as object}>{w}</Text>),
      )}
    </View>
  );
});
