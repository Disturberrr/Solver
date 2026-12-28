import { Image } from 'expo-image';
import { router } from 'expo-router';
import { type ComponentRef, useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { Button, Chip, Header, inputStyle, Notice, Press, Screen, Text } from '@/components/ui';
import { goBack } from '@/lib/nav';
import { newAttempt, setCapture, useCapture } from '@/state/capture';
import { font, radius, space, useTheme } from '@/theme';

const KEYS = ['x', 'y', '=', '+', '−', '·', '/', '(', ')', '^', '²', '√(', 'π', '<', '>', '≤', '≥', '|', '∫', "'", '→'];
const EXAMPLES = ['x² − 5x + 6 = 0', 'x + y = 5; x − y = 1', "(x·sin x)'", '∫ x² dx', 'Fe + O2 = Fe2O3', 'm = 2 кг, v = 10 м/с, Ek = ?'];

/** Проверка распознанного текста, выбор задания из нескольких и ручной ввод. */
export default function Review() {
  const t = useTheme(), { problems, crop, text } = useCapture();
  const many = problems.length > 1, manual = !crop;
  const [picked, setPicked] = useState(0);
  const [value, setValue] = useState(text || problems[0]?.text || '');
  const input = useRef<ComponentRef<typeof TextInput>>(null), sel = useRef({ start: value.length, end: value.length });
  const unsure = !manual && !many && problems[0] && problems[0].confidence < 0.8;

  const insert = (s: string) => {
    const { start, end } = sel.current;
    setValue(value.slice(0, start) + s + value.slice(end));
    sel.current = { start: start + s.length, end: start + s.length };
    input.current?.focus();
  };
  const go = () => { newAttempt(); setCapture({ text: value.trim() }); router.replace('/processing'); };

  return (
    <Screen>
      <Header title={manual ? 'Ввод задания' : many ? 'Выберите задание' : 'Проверьте условие'} onBack={goBack} />
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: space.l, gap: space.m }} keyboardShouldPersistTaps="handled">
          {crop && !many ? <Image source={{ uri: crop.uri }} style={{ width: '100%', aspectRatio: Math.min(5, Math.max(1.6, crop.width / crop.height)), borderRadius: radius.m, backgroundColor: t.sunken }} contentFit="contain" accessibilityLabel="Выделенное задание" /> : null}
          {many && problems.map((p, k) => (
            <Press key={k} accessibilityRole="radio" accessibilityState={{ checked: picked === k }} onPress={() => { setPicked(k); setValue(p.text); }} style={[styles.problem, { backgroundColor: t.surface, borderColor: picked === k ? t.accent : t.line }]}>
              <View style={[styles.dot, { borderColor: picked === k ? t.accent : t.ink3 }]}>{picked === k && <View style={[styles.fill, { backgroundColor: t.accent }]} />}</View>
              <Text style={{ flex: 1 }} numberOfLines={4}>{p.text}</Text>
            </Press>
          ))}
          {unsure ? <Notice>Некоторые символы неразборчивы. Сверьте текст со снимком.</Notice> : null}
          {many ? <Text v="small" tone="ink2" style={{ marginTop: space.s }}>Условие можно исправить</Text> : null}
          <TextInput ref={input} value={value} onChangeText={setValue} multiline autoFocus={manual} maxLength={4000} accessibilityLabel="Текст задания" placeholder="Например, 2x + 3 = 5" placeholderTextColor={t.ink3} autoCapitalize="none" autoCorrect={false} spellCheck={false}
            onSelectionChange={(e) => { sel.current = e.nativeEvent.selection; }} style={[inputStyle(t), { minHeight: 112, fontSize: 20, fontFamily: font.medium, textAlignVertical: 'top' }]} />
          <View style={styles.keys}>
            {KEYS.map((k) => <Press key={k} onPress={() => insert(k)} accessibilityLabel={`Вставить ${k}`} style={[styles.key, { backgroundColor: t.surface, borderColor: t.line }]}><Text v="heading" maxFontSizeMultiplier={1.1}>{k}</Text></Press>)}
          </View>
          {manual && !value ? (
            <View style={{ gap: space.s, marginTop: space.s }}>
              <Text v="small" tone="ink2">Примеры</Text>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.s }}>{EXAMPLES.map((e) => <Chip key={e} title={e} onPress={() => { setValue(e); sel.current = { start: e.length, end: e.length }; }} />)}</View>
            </View>
          ) : null}
        </ScrollView>
        <View style={{ padding: space.l, paddingTop: space.s }}><Button title="Решить" icon="check" disabled={!value.trim()} onPress={go} /></View>
      </KeyboardAvoidingView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  problem: { flexDirection: 'row', gap: space.m, padding: space.l, borderRadius: radius.m, borderWidth: 1.5 },
  dot: { width: 20, height: 20, borderRadius: 10, borderWidth: 2, alignItems: 'center', justifyContent: 'center', marginTop: 1 },
  fill: { width: 10, height: 10, borderRadius: 5 },
  keys: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  key: { minWidth: 44, height: 44, paddingHorizontal: 8, borderRadius: radius.s, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
});
