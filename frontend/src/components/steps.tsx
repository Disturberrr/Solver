import { StyleSheet, View } from 'react-native';
import Animated, { FadeInDown } from 'react-native-reanimated';

import type { Solution } from '@/lib/types';
import { radius, space, useTheme } from '@/theme';
import { MathView, RichText } from './math';
import { Text } from './ui';

/** Подробное решение: условие → шаги → ответ, каждый блок появляется вслед за предыдущим. */
export function Steps({ solution: s }: { solution: Solution }) {
  const t = useTheme();
  const show = (i: number) => FadeInDown.delay(80 + Math.min(i, 8) * 70).duration(260);
  return (
    <View style={{ gap: space.xl }}>
      <Animated.View entering={show(0)} style={{ gap: 6 }}>
        <Text v="small" tone="ink3">Условие</Text>
        {!s.question_latex || /[А-Яа-яЁё]{3}/.test(s.recognized_question) ? <Text>{s.recognized_question}</Text> : null}
        {s.question_latex ? <MathView latex={s.question_latex} size={19} fallback={s.recognized_question} /> : null}
      </Animated.View>
      <View>
        {s.steps.map((q, i) => (
          <Animated.View key={i} entering={show(i + 1)} style={styles.step}>
            <View style={styles.rail}>
              <View style={[styles.num, { backgroundColor: t.accentSoft }]}><Text v="small" tone="accentInk" maxFontSizeMultiplier={1} style={{ fontFamily: 'Onest_600SemiBold' }}>{i + 1}</Text></View>
              {i < s.steps.length - 1 && <View style={[styles.line, { backgroundColor: t.line }]} />}
            </View>
            <View style={styles.body}>
              <Text v="heading" style={{ paddingTop: 3 }}>{q.title}</Text>
              {q.explanation ? <RichText>{q.explanation}</RichText> : null}
              {q.formula ? <View style={[styles.formula, { backgroundColor: t.bg }]}><MathView latex={q.formula} size={18} /></View> : null}
            </View>
          </Animated.View>
        ))}
      </View>
      <Animated.View entering={show(s.steps.length + 1)} style={[styles.final, { backgroundColor: t.accentSoft }]}>
        <Text v="small" tone="accentInk">Ответ</Text>
        {s.answer_latex ? <MathView latex={s.answer_latex} size={22} color={t.accentInk} fallback={s.short_answer} /> : <Text v="title" tone="accentInk">{s.short_answer}</Text>}
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  step: { flexDirection: 'row', gap: space.m },
  rail: { alignItems: 'center', width: 28 },
  num: { width: 28, height: 28, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
  line: { width: 2, flex: 1, marginVertical: 5, borderRadius: 1 },
  body: { flex: 1, gap: 6, paddingBottom: space.xl, minWidth: 0 },
  formula: { borderRadius: radius.s, paddingHorizontal: space.m, paddingVertical: 9, marginTop: 2 },
  final: { borderRadius: radius.m, padding: space.l, gap: 6 },
});
