import { StyleSheet, View } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, { type SharedValue, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';

import type { Rect } from '@/state/capture';

const MIN_W = 72, MIN_H = 48, GRIP = 48;

export interface FrameValues { x: SharedValue<number>; y: SharedValue<number>; w: SharedValue<number>; h: SharedValue<number> }

export function useFrame(): FrameValues & { to: (r: Rect, animated?: boolean) => void; read: () => Rect } {
  const x = useSharedValue(0), y = useSharedValue(0), w = useSharedValue(0), h = useSharedValue(0);
  return {
    x, y, w, h,
    to: (r, animated) => {
      const f = (v: number) => (animated ? withTiming(v, { duration: 240 }) : v);
      x.set(f(r.x)); y.set(f(r.y)); w.set(f(r.width)); h.set(f(r.height));
    },
    read: () => ({ x: x.get(), y: y.get(), width: w.get(), height: h.get() }),
  };
}

/** Рамка выделения: тянем за углы — меняем размер, за середину — двигаем. area — допустимая область. */
export function SelectionFrame({ frame, area, dim = 'rgba(8,20,17,0.55)' }: { frame: FrameValues; area: Rect; dim?: string }) {
  const { x, y, w, h } = frame;
  const right = area.x + area.width, bottom = area.y + area.height;
  const top = useAnimatedStyle(() => ({ left: 0, right: 0, top: 0, height: Math.max(0, y.get()) }));
  const below = useAnimatedStyle(() => ({ left: 0, right: 0, top: y.get() + h.get(), bottom: 0 }));
  const left = useAnimatedStyle(() => ({ left: 0, width: Math.max(0, x.get()), top: y.get(), height: h.get() }));
  const rest = useAnimatedStyle(() => ({ left: x.get() + w.get(), right: 0, top: y.get(), height: h.get() }));
  const box = useAnimatedStyle(() => ({ left: x.get(), top: y.get(), width: w.get(), height: h.get() }));
  return (
    <View style={[StyleSheet.absoluteFill, { pointerEvents: 'box-none' }]}>
      {[top, below, left, rest].map((s, i) => <Animated.View key={i} style={[styles.dim, { backgroundColor: dim }, s]} />)}
      <Animated.View style={[styles.box, box]}>
        <Move {...{ frame, area, right, bottom }} />
        {([[0, 0], [1, 0], [0, 1], [1, 1]] as const).map(([cx, cy]) => <Corner key={`${cx}${cy}`} {...{ frame, area, right, bottom, cx, cy }} />)}
      </Animated.View>
    </View>
  );
}

interface Limits { frame: FrameValues; area: Rect; right: number; bottom: number }

function Move({ frame: { x, y, w, h }, area, right, bottom }: Limits) {
  const sx = useSharedValue(0), sy = useSharedValue(0);
  const pan = Gesture.Pan()
    .onStart(() => { sx.set(x.get()); sy.set(y.get()); })
    .onUpdate((e) => {
      x.set(Math.min(Math.max(area.x, sx.get() + e.translationX), right - w.get()));
      y.set(Math.min(Math.max(area.y, sy.get() + e.translationY), bottom - h.get()));
    });
  return <GestureDetector gesture={pan}><View accessibilityLabel="Рамка выделения" style={StyleSheet.absoluteFill} /></GestureDetector>;
}

function Corner({ frame: { x, y, w, h }, area, right, bottom, cx, cy }: Limits & { cx: 0 | 1; cy: 0 | 1 }) {
  const s = useSharedValue({ x: 0, y: 0, r: 0, b: 0 });
  const pan = Gesture.Pan()
    .minDistance(0)
    .onStart(() => { s.set({ x: x.get(), y: y.get(), r: x.get() + w.get(), b: y.get() + h.get() }); })
    .onUpdate((e) => {
      const o = s.get();
      if (cx) w.set(Math.min(Math.max(o.r + e.translationX, o.x + MIN_W), right) - o.x);
      else { const nx = Math.max(Math.min(o.x + e.translationX, o.r - MIN_W), area.x); x.set(nx); w.set(o.r - nx); }
      if (cy) h.set(Math.min(Math.max(o.b + e.translationY, o.y + MIN_H), bottom) - o.y);
      else { const ny = Math.max(Math.min(o.y + e.translationY, o.b - MIN_H), area.y); y.set(ny); h.set(o.b - ny); }
    });
  return (
    <GestureDetector gesture={pan}>
      <View style={[styles.grip, cx ? { right: -GRIP / 2 + 2 } : { left: -GRIP / 2 + 2 }, cy ? { bottom: -GRIP / 2 + 2 } : { top: -GRIP / 2 + 2 }]}>
        <Bracket cx={cx} cy={cy} color="#FFFFFF" style={{ position: 'absolute', [cx ? 'right' : 'left']: GRIP / 2 - 4, [cy ? 'bottom' : 'top']: GRIP / 2 - 4 }} />
      </View>
    </GestureDetector>
  );
}

export function Bracket({ cx, cy, color, size = 26, style }: { cx: 0 | 1; cy: 0 | 1; color: string; size?: number; style?: object }) {
  return (
    <View style={[{
      width: size, height: size, borderColor: color,
      [cx ? 'borderRightWidth' : 'borderLeftWidth']: 4, [cy ? 'borderBottomWidth' : 'borderTopWidth']: 4,
      [cy ? (cx ? 'borderBottomRightRadius' : 'borderBottomLeftRadius') : cx ? 'borderTopRightRadius' : 'borderTopLeftRadius']: 9,
    }, style]} />
  );
}

/** Четыре неподвижных уголка — мотив видоискателя на главном экране и заставке. */
export function Brackets({ color, size = 26, inset = 14 }: { color: string; size?: number; inset?: number }) {
  return (
    <View style={[StyleSheet.absoluteFill, { pointerEvents: 'none' }]}>
      {([[0, 0], [1, 0], [0, 1], [1, 1]] as const).map(([cx, cy]) => (
        <Bracket key={`${cx}${cy}`} cx={cx} cy={cy} color={color} size={size} style={{ position: 'absolute', [cx ? 'right' : 'left']: inset, [cy ? 'bottom' : 'top']: inset }} />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  dim: { position: 'absolute', pointerEvents: 'none' },
  box: { position: 'absolute' },
  grip: { position: 'absolute', width: GRIP, height: GRIP, zIndex: 2 },
});
