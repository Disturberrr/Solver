import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import Animated, { FadeIn, FadeOut, LinearTransition } from 'react-native-reanimated';

import { useToggleSaved } from '@/lib/queries';
import { subjectOf } from '@/lib/subjects';
import type { SolutionCard } from '@/lib/types';
import { radius, softShadow, space, useTheme } from '@/theme';
import { Icon } from './icon';
import { MathView } from './math';
import { IconButton, Press, Skeleton, Text } from './ui';

const DAY = 86_400_000;
export function when(iso: string): string {
  const d = new Date(iso), now = new Date();
  const days = Math.round((new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() - new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()) / DAY);
  if (days === 0) return d.toLocaleTimeString('ru', { hour: '2-digit', minute: '2-digit' });
  return days === 1 ? 'Вчера' : d.toLocaleDateString('ru', { day: 'numeric', month: 'short' });
}

export function SolutionRow({ item, onDelete }: { item: SolutionCard; onDelete?: () => void }) {
  const t = useTheme(), save = useToggleSaved(), s = subjectOf(item.subject);
  return (
    <Animated.View entering={FadeIn.duration(220)} exiting={FadeOut.duration(140)} layout={LinearTransition.duration(200)} style={[styles.card, { backgroundColor: t.surface }, softShadow(t)]}>
      <Press onPress={() => router.push(`/answer/${item.id}`)} accessibilityLabel={`${item.question}. Ответ: ${item.solution.short_answer}`} style={styles.main}>
        <View style={styles.meta}>
          <Icon name={s.icon} size={14} color={t.ink3} />
          <Text v="small" tone="ink3" numberOfLines={1} style={{ flexShrink: 1 }}>{item.topicTitle}</Text>
          <Text v="small" tone="ink3">· {when(item.createdAt)}</Text>
        </View>
        <Text numberOfLines={2} v="label">{item.question}</Text>
        <View style={{ pointerEvents: 'none' }}>
          {item.solution.answer_latex && item.solution.answer_latex.length < 60 && !item.solution.answer_latex.includes('begin')
            ? <MathView latex={item.solution.answer_latex} size={18} color={t.accentInk} fallback={item.solution.short_answer} />
            : <Text v="heading" tone="accentInk" numberOfLines={2}>{item.solution.short_answer}</Text>}
        </View>
      </Press>
      <View style={styles.actions}>
        <IconButton name="bookmark" label={item.saved ? 'Убрать из сохранённых' : 'Сохранить'} size={20} color={item.saved ? t.onAccent : t.ink3} bg={item.saved ? t.accent : undefined} onPress={() => save.mutate(item)} />
        {onDelete ? <IconButton name="trash-2" label="Удалить" size={19} color={t.ink3} onPress={onDelete} /> : null}
      </View>
    </Animated.View>
  );
}

export function RowSkeleton() {
  const t = useTheme();
  return (
    <View style={[styles.card, { backgroundColor: t.surface, padding: space.l, flexDirection: 'column', gap: 10 }, softShadow(t)]}>
      <Skeleton width="38%" height={12} /><Skeleton width="80%" /><Skeleton width="30%" height={20} />
    </View>
  );
}

const styles = StyleSheet.create({
  card: { flexDirection: 'row', borderRadius: radius.l },
  main: { flex: 1, padding: space.l, paddingRight: 0, gap: 6 },
  meta: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  actions: { padding: space.xs + 2, justifyContent: 'space-between' },
});
