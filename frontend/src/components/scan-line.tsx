import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withRepeat, withTiming } from 'react-native-reanimated';

/** Линия сканера, плавно идущая сверху вниз и обратно. */
export function ScanLine({ color, duration = 1900 }: { color: string; duration?: number }) {
  const [h, setH] = useState(0), p = useSharedValue(0), still = useReducedMotion();
  useEffect(() => {
    if (still) p.set(0.5);
    else p.set(withRepeat(withTiming(1, { duration, easing: Easing.inOut(Easing.quad) }), -1, true));
  }, [p, duration, still]);
  const a = useAnimatedStyle(() => ({ transform: [{ translateY: p.get() * Math.max(0, h - 2) }] }));
  return (
    <View style={[StyleSheet.absoluteFill, { pointerEvents: 'none', overflow: 'hidden' }]} onLayout={(e) => setH(e.nativeEvent.layout.height)}>
      <Animated.View style={[{ height: 2, borderRadius: 1, backgroundColor: color }, a]} />
    </View>
  );
}
