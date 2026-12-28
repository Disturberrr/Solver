import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useSharedValue, withDelay, withTiming } from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

import { Brackets } from './frame';

/** Уголки видоискателя сходятся на «x =», и заставка растворяется в приложении. */
export function AnimatedSplash({ onDone }: { onDone: () => void }) {
  const p = useSharedValue(0), out = useSharedValue(1);
  useEffect(() => {
    p.set(withTiming(1, { duration: 520, easing: Easing.out(Easing.cubic) }));
    out.set(withDelay(720, withTiming(0, { duration: 260 }, () => scheduleOnRN(onDone))));
    // в фоновой вкладке анимации стоят — заставка всё равно должна уйти
    const id = setTimeout(onDone, 1600);
    return () => clearTimeout(id);
  }, [p, out, onDone]);
  const wrap = useAnimatedStyle(() => ({ opacity: out.get() }));
  const box = useAnimatedStyle(() => ({ transform: [{ scale: 1.5 - 0.5 * p.get() }], opacity: 0.3 + 0.7 * p.get() }));
  const mark = useAnimatedStyle(() => ({ opacity: p.get() }));
  return (
    <Animated.View style={[StyleSheet.absoluteFill, styles.wrap, wrap]}>
      <View style={{ width: 150, height: 110, alignItems: 'center', justifyContent: 'center' }}>
        <Animated.View style={[StyleSheet.absoluteFill, box]}><Brackets color="#FFFFFF" size={30} inset={0} /></Animated.View>
        <Animated.Text style={[styles.mark, mark]}>x = ?</Animated.Text>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  wrap: { backgroundColor: '#0A7A69', alignItems: 'center', justifyContent: 'center', zIndex: 200 },
  mark: { color: '#FFFFFF', fontSize: 40, fontFamily: 'Onest_600SemiBold' },
});
