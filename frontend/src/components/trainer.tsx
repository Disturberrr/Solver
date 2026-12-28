import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { TextInput, View } from 'react-native';
import Animated, { FadeInDown } from 'react-native-reanimated';

import { api, errorText } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { rememberSolution } from '@/lib/queries';
import { newAttempt } from '@/state/capture';
import { radius, space, useTheme } from '@/theme';
import { MathView, RichText } from './math';
import { Button, inputStyle, Notice, Text } from './ui';

/** Тренировка: сначала подсказка и своя попытка, полный разбор — по отдельной кнопке. */
export function Trainer({ text }: { text: string }) {
  const t = useTheme(), [answer, setAnswer] = useState('');
  const hint = useMutation({ mutationFn: () => api.hint(text) });
  const check = useMutation({ mutationFn: () => api.check(text, answer), onSuccess: (r) => (r.correct ? haptic.success() : haptic.error()) });
  const explain = useMutation({ mutationFn: () => api.solve(text, 'screen', newAttempt()), onSuccess: (c) => { rememberSolution(c); router.push(`/answer/${c.id}?open=1`); } });
  const error = hint.error ?? check.error ?? explain.error;
  return (
    <Animated.View entering={FadeInDown.duration(220)} style={{ gap: space.m }}>
      {hint.data ? (
        <View style={{ backgroundColor: t.accentSoft, borderRadius: radius.m, padding: space.l, gap: space.s }}>
          <Text v="label" tone="accentInk">{hint.data.topic_title}</Text>
          <RichText tone="ink">{hint.data.idea}</RichText>
          {hint.data.formula ? <MathView latex={hint.data.formula} size={18} /> : null}
          {hint.data.question ? <RichText>{hint.data.question}</RichText> : null}
        </View>
      ) : <Button title="Подсказка" icon="help-circle" kind="secondary" loading={hint.isPending} onPress={() => hint.mutate()} />}
      <View style={{ flexDirection: 'row', gap: space.s }}>
        <TextInput value={answer} onChangeText={(v) => { setAnswer(v); if (check.data) check.reset(); }} placeholder="Ваш ответ" placeholderTextColor={t.ink3} accessibilityLabel="Ваш ответ" autoCapitalize="none" autoCorrect={false} onSubmitEditing={() => answer.trim() && check.mutate()} style={[inputStyle(t), { flex: 1, minWidth: 0 }]} />
        <Button title="Проверить" loading={check.isPending} disabled={!answer.trim()} onPress={() => check.mutate()} />
      </View>
      {check.data ? <Notice tone={check.data.correct ? 'accent' : 'warn'} icon={check.data.correct ? 'check-circle' : 'rotate-ccw'}><RichText tone="ink">{check.data.feedback}</RichText></Notice> : null}
      {error ? <Notice tone="danger">{errorText(error)}</Notice> : null}
      <Button title="Пошаговый разбор" icon="list" kind="ghost" loading={explain.isPending} onPress={() => explain.mutate()} />
    </Animated.View>
  );
}
