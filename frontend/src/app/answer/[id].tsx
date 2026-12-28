import * as Clipboard from 'expo-clipboard';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, { Easing, FadeIn, FadeInDown, interpolate, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { scheduleOnRN } from 'react-native-worklets';

import { Icon } from '@/components/icon';
import { MathView, RichText } from '@/components/math';
import { Paper } from '@/components/paper';
import { Steps } from '@/components/steps';
import { toast } from '@/components/toast';
import { Button, Empty, Header, IconButton, Notice, Press, Screen, Skeleton, Text } from '@/components/ui';
import { errorText } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { goBack } from '@/lib/nav';
import { useSolution, useToggleSaved } from '@/lib/queries';
import { subjectOf } from '@/lib/subjects';
import type { SolutionCard } from '@/lib/types';
import { setCapture } from '@/state/capture';
import { softShadow, space, useTheme } from '@/theme';

const PEEK = 148, TOP = 60;

export default function Answer() {
  const { id, open } = useLocalSearchParams<{ id: string; open?: string }>();
  const q = useSolution(id);
  if (q.data) return <Result card={q.data} startOpen={open === '1'} />;
  return (
    <Screen>
      <Header onBack={goBack} />
      {q.isError
        ? <Empty icon="alert-circle" title="Решение не открылось" text={errorText(q.error)} action={<Button title="Повторить" kind="secondary" onPress={() => q.refetch()} />} />
        : <View style={{ padding: space.l, gap: space.l }}><Skeleton width="60%" height={24} /><Paper style={{ padding: space.xxl, paddingLeft: 48 }}><Skeleton width="50%" height={40} /></Paper></View>}
    </Screen>
  );
}

function Result({ card, startOpen }: { card: SolutionCard; startOpen: boolean }) {
  const t = useTheme(), i = useSafeAreaInsets(), save = useToggleSaved(), s = card.solution, subject = subjectOf(card.subject);
  const [h, setH] = useState(0), [open, setOpen] = useState(startOpen), [mounted, setMounted] = useState(startOpen);
  const peek = PEEK + i.bottom, travel = Math.max(0, h - TOP - peek);
  const p = useSharedValue(startOpen ? 1 : 0), from = useSharedValue(0);

  useEffect(() => { p.set(withTiming(open ? 1 : 0, { duration: 340, easing: Easing.out(Easing.cubic) })); }, [open, p]);
  const toggle = (v: boolean) => { if (v) setMounted(true); if (v !== open) haptic.tap(); setOpen(v); };
  const pan = Gesture.Pan().activeOffsetY([-8, 8])
    .onStart(() => { from.set(p.get()); scheduleOnRN(setMounted, true); })
    .onUpdate((e) => { if (travel) p.set(Math.min(1, Math.max(0, from.get() - e.translationY / travel))); })
    .onEnd((e) => {
      const to = Math.abs(e.velocityY) > 500 ? e.velocityY < 0 : p.get() > 0.4;
      p.set(withTiming(to ? 1 : 0, { duration: 240 }));
      scheduleOnRN(setOpen, to);
    });
  const sheet = useAnimatedStyle(() => ({ transform: [{ translateY: (1 - p.get()) * travel }] }));
  const arrow = useAnimatedStyle(() => ({ transform: [{ rotate: `${p.get() * 180}deg` }] }));
  const behind = useAnimatedStyle(() => ({ opacity: interpolate(p.get(), [0, 1], [1, 0.25]) }));

  const copy = async () => {
    const ok = await Clipboard.setStringAsync(s.short_answer).catch(() => false);
    toast(ok ? 'Ответ скопирован' : 'Не удалось скопировать', { icon: ok ? 'check' : 'alert-circle' });
  };
  const edit = () => { setCapture({ text: s.recognized_question, problems: [], crop: null, source: card.source === 'screen' ? 'manual' : card.source }); router.push('/review'); };

  return (
    <Screen edges="top">
      <View style={{ flex: 1, overflow: 'hidden' }} onLayout={(e) => setH(e.nativeEvent.layout.height)}>
        <Header onBack={goBack} right={<IconButton name="edit-3" label="Изменить условие" onPress={edit} />} />
        <Animated.View style={[{ flex: 1 }, behind]} aria-hidden={open}>
          <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={[styles.page, { paddingBottom: peek + space.xl }]}>
            <Animated.View entering={FadeIn.duration(220)} style={{ gap: space.s }}>
              <View style={styles.topic}><Icon name={subject.icon} size={15} color={t.ink3} /><Text v="small" tone="ink3">{s.topic_title}</Text></View>
              {s.question_latex ? <MathView latex={s.question_latex} size={24} fallback={s.recognized_question} /> : <Text v="title">{s.recognized_question}</Text>}
            </Animated.View>

            <Animated.View entering={FadeInDown.delay(110).duration(320)}>
              <Paper style={styles.answer}>
                <Text v="small" tone="ink2">Ответ</Text>
                {s.answer_latex ? <MathView latex={s.answer_latex} size={s.answer_latex.length > 70 ? 26 : 36} fallback={s.short_answer} /> : <Text v={s.short_answer.length > 60 ? 'title' : 'display'}>{s.short_answer}</Text>}
                {s.alternatives.length > 0 && <View style={{ gap: 4 }}>{s.alternatives.map((a) => <MathView key={a} latex={a} size={18} color={t.ink2} />)}</View>}
              </Paper>
            </Animated.View>

            {s.verified ? <Animated.View entering={FadeIn.delay(380)} style={styles.topic}><Icon name="check-circle" size={16} color={t.accentInk} /><Text v="small" tone="accentInk">Проверено точным вычислением</Text></Animated.View> : null}
            {s.warnings.map((w) => <Notice key={w}><RichText tone="warn">{w}</RichText></Notice>)}
          </ScrollView>
        </Animated.View>

        {h > 0 && (
          <Animated.View style={[styles.sheet, { height: h - TOP, top: TOP, backgroundColor: t.surface }, softShadow(t, 2), sheet]}>
            <GestureDetector gesture={pan}>
              <View style={styles.handle}>
                <Press quiet onPress={() => toggle(!open)} accessibilityLabel={open ? 'Свернуть решение' : 'Показать решение'} accessibilityState={{ expanded: open }} style={styles.toggle}>
                  <View style={[styles.round, { backgroundColor: t.accent }]}><Animated.View style={arrow}><Icon name="chevron-up" size={24} color={t.onAccent} /></Animated.View></View>
                  <View style={{ flex: 1 }}><Text v="heading">{open ? 'Подробное решение' : 'Показать решение'}</Text><Text v="small" tone="ink2">{stepsWord(s.steps.length)} с объяснением</Text></View>
                </Press>
              </View>
            </GestureDetector>
            <View style={styles.actions}>
              <Button title="Копировать" icon="copy" kind="secondary" onPress={copy} style={styles.half} />
              <Button title={card.saved ? 'Сохранено' : 'Сохранить'} icon={card.saved ? 'check' : 'bookmark'} kind={card.saved ? 'primary' : 'secondary'} onPress={() => save.mutate(card, { onError: (e) => toast(errorText(e), { icon: 'alert-circle' }) })} style={styles.half} />
            </View>
            {mounted && <ScrollView aria-hidden={!open} contentContainerStyle={{ padding: space.l, paddingTop: space.s, paddingBottom: i.bottom + space.xxl }}><Steps solution={s} /></ScrollView>}
          </Animated.View>
        )}
      </View>
    </Screen>
  );
}

function stepsWord(n: number) {
  const m = n % 10, c = n % 100;
  return `${n} ${m === 1 && c !== 11 ? 'шаг' : m > 1 && m < 5 && (c < 12 || c > 14) ? 'шага' : 'шагов'}`;
}

const styles = StyleSheet.create({
  page: { padding: space.l, gap: space.l },
  topic: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  answer: { paddingVertical: space.xl, paddingLeft: 46, paddingRight: space.l, gap: space.m, minHeight: 170, justifyContent: 'center' },
  sheet: { position: 'absolute', left: 0, right: 0, borderTopLeftRadius: 26, borderTopRightRadius: 26 },
  handle: { paddingHorizontal: space.l, paddingTop: space.m },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: space.m, minHeight: 56 },
  round: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  actions: { flexDirection: 'row', gap: space.s, padding: space.l, paddingTop: space.s },
  half: { flex: 1, minHeight: 48, paddingHorizontal: 10 },
});
