import { type PropsWithChildren, useId, useState } from 'react';
import { type StyleProp, StyleSheet, View, type ViewStyle } from 'react-native';
import Svg, { Defs, Line, Path, Pattern, Rect } from 'react-native-svg';

import { radius, softShadow, useTheme } from '@/theme';

/** Лист в клетку с красным полем — фирменный фон ответа и сканера. */
export function Paper({ children, style, margin = true, cell = 20 }: PropsWithChildren<{ style?: StyleProp<ViewStyle>; margin?: boolean; cell?: number }>) {
  const t = useTheme(), id = 'g' + useId().replace(/[^\w]/g, '');
  const [s, setS] = useState({ width: 0, height: 0 });
  return (
    <View style={[{ borderRadius: radius.l, backgroundColor: t.surface }, softShadow(t), style]} onLayout={(e) => setS(e.nativeEvent.layout)}>
      <View style={[StyleSheet.absoluteFill, { borderRadius: radius.l, overflow: 'hidden', pointerEvents: 'none' }]}>
        {s.width > 0 && (
          <Svg width={s.width} height={s.height}>
            <Defs>
              <Pattern id={id} width={cell} height={cell} patternUnits="userSpaceOnUse">
                <Path d={`M${cell} 0H0V${cell}`} stroke={t.grid} strokeWidth={1} fill="none" />
              </Pattern>
            </Defs>
            <Rect width={s.width} height={s.height} fill={`url(#${id})`} />
            {margin && <Line x1={cell * 1.5} y1={0} x2={cell * 1.5} y2={s.height} stroke={t.margin} strokeWidth={1.5} />}
          </Svg>
        )}
      </View>
      {children}
    </View>
  );
}
