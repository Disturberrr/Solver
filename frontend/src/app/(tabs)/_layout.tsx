import { Redirect, Tabs } from 'expo-router';
import type { ComponentProps } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { useAnimatedStyle, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { type FeatherName, Icon } from '@/components/icon';
import { Press, Text } from '@/components/ui';
import { useSettings } from '@/state/settings';
import { COLUMN, useTheme } from '@/theme';

const TABS: Record<string, { title: string; icon: FeatherName }> = {
  index: { title: 'Главная', icon: 'home' }, history: { title: 'История', icon: 'clock' },
  saved: { title: 'Сохранённые', icon: 'bookmark' }, profile: { title: 'Профиль', icon: 'user' },
};
type BarProps = Parameters<NonNullable<ComponentProps<typeof Tabs>['tabBar']>>[0];

export default function TabsLayout() {
  const t = useTheme(), { onboarded } = useSettings();
  if (!onboarded) return <Redirect href="/onboarding" />;
  return (
    <Tabs tabBar={(p) => <Bar {...p} />} screenOptions={{ headerShown: false, animation: 'shift', sceneStyle: { backgroundColor: t.bg } }}>
      {Object.entries(TABS).map(([name, o]) => <Tabs.Screen key={name} name={name} options={{ title: o.title }} />)}
    </Tabs>
  );
}

function Bar({ state, navigateToTab }: BarProps) {
  const t = useTheme(), i = useSafeAreaInsets();
  return (
    <View style={{ backgroundColor: t.surface, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: t.line, paddingBottom: Math.max(i.bottom, 6) }}>
      <View accessibilityRole="tablist" style={styles.row}>
        {state.routes.map((r, k) => {
          const focused = state.index === k;
          return (
            <Item key={r.key} {...TABS[r.name]} focused={focused} onPress={() => navigateToTab(r.key)} />
          );
        })}
      </View>
    </View>
  );
}

function Item({ title, icon, focused, onPress }: { title: string; icon: FeatherName; focused: boolean; onPress: () => void }) {
  const t = useTheme();
  const pill = useAnimatedStyle(() => ({ opacity: withTiming(focused ? 1 : 0, { duration: 180 }), transform: [{ scaleX: withTiming(focused ? 1 : 0.6, { duration: 180 }) }] }));
  return (
    <Press onPress={onPress} accessibilityRole="tab" accessibilityLabel={title} accessibilityState={{ selected: focused }} style={styles.item}>
      <View style={styles.icon}>
        <Animated.View style={[StyleSheet.absoluteFill, { borderRadius: 16, backgroundColor: t.accentSoft }, pill]} />
        <Icon name={icon} size={21} color={focused ? t.accentInk : t.ink3} />
      </View>
      <Text v="small" numberOfLines={1} maxFontSizeMultiplier={1.1} tone={focused ? 'accentInk' : 'ink3'} style={{ fontSize: 12, lineHeight: 16, fontFamily: 'Onest_500Medium' }}>{title}</Text>
    </Press>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', width: '100%', maxWidth: COLUMN, alignSelf: 'center', paddingTop: 7 },
  item: { flex: 1, alignItems: 'center', gap: 3, minHeight: 50 },
  icon: { width: 60, height: 32, alignItems: 'center', justifyContent: 'center' },
});
