import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { FadeInUp, FadeOutUp } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { createStore } from '@/state/store';
import { radius, softShadow, space, useTheme } from '@/theme';
import { type FeatherName, Icon } from './icon';
import { Press, Text } from './ui';

interface Message { text: string; icon?: FeatherName; action?: { title: string; run: () => void }; ms?: number }
const store = createStore<{ msg: Message | null }>({ msg: null });

export const toast = (text: string, o: Omit<Message, 'text'> = {}) => store.set({ msg: { text, ...o } });

export function ToastHost() {
  const { msg } = store.useValue(), t = useTheme(), i = useSafeAreaInsets();
  useEffect(() => {
    if (!msg) return;
    const id = setTimeout(() => store.set({ msg: null }), msg.ms ?? 2600);
    return () => clearTimeout(id);
  }, [msg]);
  if (!msg) return null;
  return (
    <View style={[styles.host, { top: i.top + 8 }]}>
      <Animated.View key={msg.text} entering={FadeInUp.duration(200)} exiting={FadeOutUp.duration(150)} accessibilityLiveRegion="polite" style={[styles.box, { backgroundColor: t.surface, borderColor: t.line }, softShadow(t)]}>
        <Icon name={msg.icon ?? 'check'} size={18} color={t.accentInk} />
        <Text v="label" numberOfLines={3} style={{ flexShrink: 1 }}>{msg.text}</Text>
        {msg.action && <Press onPress={() => { store.set({ msg: null }); msg.action!.run(); }} hitSlop={8}><Text v="label" tone="accentInk">{msg.action.title}</Text></Press>}
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  host: { position: 'absolute', left: 0, right: 0, alignItems: 'center', paddingHorizontal: space.l, zIndex: 100, pointerEvents: 'box-none' },
  box: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 16, paddingVertical: 12, borderRadius: radius.m, borderWidth: 1, maxWidth: 480 },
});
