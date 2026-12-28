import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { FadeIn, FadeInRight, LinearTransition } from 'react-native-reanimated';

import { Brackets } from '@/components/frame';
import { Icon } from '@/components/icon';
import { MathView } from '@/components/math';
import { Paper } from '@/components/paper';
import { ScanLine } from '@/components/scan-line';
import { Button, Screen, Text } from '@/components/ui';
import { updateSettings } from '@/state/settings';
import { radius, softShadow, space, useTheme } from '@/theme';

const PAGES = [
  { title: 'Наведите рамку на задание', text: 'Печатный текст или рукопись, одно задание или целая страница. Рамку можно растянуть пальцем.' },
  { title: 'Сначала ответ, потом решение', text: 'Краткий ответ появляется сразу. Потяните его вверх, чтобы увидеть каждый шаг с объяснением.' },
  { title: 'Тренируйтесь честно', text: 'Приложение подскажет с чего начать и проверит ваш ответ. Во время контрольных и экзаменов подсказки по экрану отключаются.' },
];

export default function Onboarding() {
  const t = useTheme(), [i, setI] = useState(0), last = i === PAGES.length - 1;
  const done = () => { updateSettings({ onboarded: true }); router.replace('/'); };
  return (
    <Screen style={{ padding: space.xl }}>
      <View style={{ height: 48, alignItems: 'flex-end' }}>{!last && <Button title="Пропустить" kind="ghost" onPress={done} style={{ minHeight: 44, paddingHorizontal: 8 }} />}</View>
      <Animated.View key={i} entering={FadeInRight.duration(260)} style={{ flex: 1, justifyContent: 'center', gap: space.xxl }}>
        <View style={{ height: 240, justifyContent: 'center' }}>{[<Scan key="s" />, <Answer key="a" />, <Train key="t" />][i]}</View>
        <View style={{ gap: space.m }}>
          <Text v="display" accessibilityRole="header">{PAGES[i].title}</Text>
          <Text tone="ink2">{PAGES[i].text}</Text>
        </View>
      </Animated.View>
      <View style={{ gap: space.xl }}>
        <View accessibilityLabel={`Шаг ${i + 1} из ${PAGES.length}`} style={{ flexDirection: 'row', gap: 6 }}>
          {PAGES.map((_, k) => <Animated.View key={k} layout={LinearTransition.duration(200)} style={{ height: 6, borderRadius: 3, width: k === i ? 26 : 6, backgroundColor: k === i ? t.accent : t.line }} />)}
        </View>
        <Button title={last ? 'Начать' : 'Далее'} onPress={() => (last ? done() : setI(i + 1))} />
      </View>
    </Screen>
  );
}

function Scan() {
  const t = useTheme();
  return <Paper style={{ height: 200 }}><View style={styles.scan}><MathView latex="x^2 - 5x + 6 = 0" size={30} center /><ScanLine color={t.accent} /></View><Brackets color={t.accent} inset={18} /></Paper>;
}

function Answer() {
  const t = useTheme();
  return (
    <View style={{ gap: space.m }}>
      <Paper style={{ paddingVertical: 26, paddingLeft: 44, paddingRight: 16 }}><MathView latex="x_1 = 2,\quad x_2 = 3" size={27} /></Paper>
      {['D = b^2 - 4ac = 1', 'x = \\frac{5 \\pm 1}{2}'].map((f, k) => (
        <Animated.View key={f} entering={FadeIn.delay(300 + k * 250)} style={[styles.line, { backgroundColor: t.surface }, softShadow(t)]}><Text v="label" tone="accentInk">{k + 1}</Text><MathView latex={f} size={16} /></Animated.View>
      ))}
    </View>
  );
}

function Train() {
  const t = useTheme();
  return (
    <View style={{ gap: space.m }}>
      <View style={[styles.line, { backgroundColor: t.surface }, softShadow(t)]}><Icon name="help-circle" color={t.accentInk} /><Text style={{ flex: 1 }}>Какие два числа дают в произведении 6, а в сумме 5?</Text></View>
      <Animated.View entering={FadeIn.delay(350)} style={[styles.line, { backgroundColor: t.accentSoft, alignSelf: 'flex-end' }]}><Text tone="accentInk">2 и 3</Text><Icon name="check" color={t.accentInk} /></Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  scan: { position: 'absolute', left: 44, right: 26, top: 36, bottom: 36, justifyContent: 'center' },
  line: { flexDirection: 'row', alignItems: 'center', gap: space.m, paddingHorizontal: space.l, paddingVertical: space.m, borderRadius: radius.m },
});
