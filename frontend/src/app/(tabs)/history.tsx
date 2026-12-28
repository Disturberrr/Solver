import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, TextInput, View } from 'react-native';

import { SolutionList } from '@/components/solution-list';
import { Button, Chip, Empty, IconButton, inputStyle, Screen, Text } from '@/components/ui';
import { api } from '@/lib/api';
import { subjectOf } from '@/lib/subjects';
import { space, useTheme } from '@/theme';

export default function History() {
  const t = useTheme();
  const [text, setText] = useState(''), [q, setQ] = useState(''), [subject, setSubject] = useState<string>();
  useEffect(() => { const id = setTimeout(() => setQ(text.trim()), 300); return () => clearTimeout(id); }, [text]);
  const stats = useQuery({ queryKey: ['stats'], queryFn: api.stats });
  const subjects = stats.data?.subjects ?? [];
  const filtered = !!(q || subject);
  return (
    <Screen edges="top">
      <View style={{ paddingHorizontal: space.l, paddingTop: space.l, gap: space.m }}>
        <Text v="display" accessibilityRole="header">История</Text>
        <View>
          <TextInput value={text} onChangeText={setText} placeholder="Поиск по заданиям и ответам" placeholderTextColor={t.ink3} accessibilityLabel="Поиск по истории" returnKeyType="search" style={[inputStyle(t), { paddingRight: 48 }]} />
          {text ? <View style={{ position: 'absolute', right: 3, top: 3 }}><IconButton name="x" label="Очистить поиск" size={18} color={t.ink3} onPress={() => setText('')} /></View> : null}
        </View>
      </View>
      {subjects.length > 1 && (
        <View><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ paddingHorizontal: space.l, paddingTop: space.m, gap: space.s }}>
          <Chip title="Все" active={!subject} onPress={() => setSubject(undefined)} />
          {subjects.map((s) => <Chip key={s.subject} title={subjectOf(s.subject).title} icon={subjectOf(s.subject).icon} active={subject === s.subject} onPress={() => setSubject(subject === s.subject ? undefined : s.subject)} />)}
        </ScrollView></View>
      )}
      <View style={{ flex: 1 }}>
        <SolutionList query={{ q, subject }} empty={filtered
          ? <Empty icon="search" title="Ничего не нашлось" text="Измените запрос или выберите другой предмет." action={<Button title="Сбросить" kind="secondary" onPress={() => { setText(''); setSubject(undefined); }} />} />
          : <Empty icon="clock" title="Здесь появятся решения" text="Каждое решённое задание сохраняется автоматически." action={<Button title="Сканировать" icon="camera" onPress={() => router.push('/camera')} />} />} />
      </View>
    </Screen>
  );
}
