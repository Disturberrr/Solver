import { router } from 'expo-router';
import { RefreshControl, ScrollView, StyleSheet, View } from 'react-native';

import { Brackets } from '@/components/frame';
import { type FeatherName, Icon } from '@/components/icon';
import { MathView } from '@/components/math';
import { Paper } from '@/components/paper';
import { ScanLine } from '@/components/scan-line';
import { RowSkeleton, SolutionRow } from '@/components/solution-row';
import { Button, IconButton, Notice, Press, Screen, Text } from '@/components/ui';
import { errorText } from '@/lib/api';
import { pickFromGallery } from '@/lib/pick';
import { useSolutions } from '@/lib/queries';
import { setCapture } from '@/state/capture';
import { radius, softShadow, space, useTheme } from '@/theme';

export default function Home() {
  const t = useTheme(), recent = useSolutions({ limit: 3 });
  const items = recent.data?.pages[0]?.items.slice(0, 3) ?? [];
  return (
    <Screen edges="top">
      <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={styles.page} refreshControl={<RefreshControl refreshing={recent.isRefetching} onRefresh={() => void recent.refetch()} tintColor={t.accent} />}>
        <View style={styles.top}>
          <Text v="display" accessibilityRole="header" style={{ flex: 1 }}>Сфотографируйте задание</Text>
          <IconButton name="settings" label="Настройки" onPress={() => router.push('/settings')} />
        </View>

        <Press quiet onPress={() => router.push('/camera')} accessibilityLabel="Открыть камеру">
          <Paper style={styles.hero}>
            <View style={styles.view}>
              <MathView latex="2x + 3 = 5" size={34} center />
              <ScanLine color={t.accent} duration={2600} />
            </View>
            <Brackets color={t.accent} size={28} inset={18} />
          </Paper>
        </Press>
        <Button title="Сканировать" icon="camera" onPress={() => router.push('/camera')} style={{ minHeight: 60 }} />

        <View style={styles.row}>
          <Way icon="image" title="Из галереи" onPress={() => pickFromGallery()} />
          <Way icon="edit-3" title="Ввести" onPress={() => { setCapture({ text: '', problems: [], crop: null, source: 'manual' }); router.push('/review'); }} />
          <Way icon="monitor" title="С экрана" onPress={() => router.push('/screen-share')} />
        </View>

        {(items.length > 0 || recent.isLoading || recent.isError) && <Text v="title" style={{ marginTop: space.m }}>Недавние</Text>}
        {recent.isError ? <Notice tone="danger" icon="wifi-off">{errorText(recent.error)}</Notice> : null}
        {recent.isLoading ? <RowSkeleton /> : items.map((i) => <SolutionRow key={i.id} item={i} />)}
      </ScrollView>
    </Screen>
  );
}

function Way({ icon, title, onPress }: { icon: FeatherName; title: string; onPress: () => void }) {
  const t = useTheme();
  return (
    <Press onPress={onPress} accessibilityLabel={title} style={[styles.way, { backgroundColor: t.surface }, softShadow(t)]}>
      <Icon name={icon} size={22} color={t.accentInk} />
      <Text v="label" numberOfLines={1} maxFontSizeMultiplier={1.2}>{title}</Text>
    </Press>
  );
}

const styles = StyleSheet.create({
  page: { padding: space.l, gap: space.m, paddingBottom: space.xxl },
  top: { flexDirection: 'row', alignItems: 'flex-start', marginBottom: space.xs },
  hero: { height: 208 },
  view: { position: 'absolute', left: 44, right: 26, top: 36, bottom: 36, justifyContent: 'center' },
  row: { flexDirection: 'row', gap: space.m },
  way: { flex: 1, minHeight: 78, borderRadius: radius.l, alignItems: 'center', justifyContent: 'center', gap: 7, padding: space.s },
});
