import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { confirm } from '@/components/dialog';
import { ListItem } from '@/components/list-item';
import { toast } from '@/components/toast';
import { Button, Card, Chip, Empty, inputStyle, Screen, Skeleton, Text } from '@/components/ui';
import { api, errorText } from '@/lib/api';
import { subjectOf } from '@/lib/subjects';
import type { User } from '@/lib/types';
import { font, space, useTheme } from '@/theme';

export default function Profile() {
  const t = useTheme(), qc = useQueryClient();
  const me = useQuery({ queryKey: ['me'], queryFn: api.me });
  const stats = useQuery({ queryKey: ['stats'], queryFn: api.stats });
  const reset = () => { qc.clear(); qc.invalidateQueries(); };
  const fail = (e: unknown) => toast(errorText(e), { icon: 'alert-circle' });
  if (me.isError) return <Screen edges="top"><Empty icon="wifi-off" title="Не удалось загрузить" text={errorText(me.error)} action={<Button title="Повторить" kind="secondary" onPress={() => me.refetch()} />} /></Screen>;
  const s = stats.data, max = Math.max(1, ...(s?.subjects.map((x) => x.count) ?? []));
  return (
    <Screen edges="top">
      <ScrollView contentContainerStyle={{ padding: space.l, gap: space.l }} keyboardShouldPersistTaps="handled">
        <Text v="display" accessibilityRole="header">Профиль</Text>
        {me.data ? <About key={me.data.id} user={me.data} /> : <Card><Skeleton width="50%" height={24} /></Card>}

        <Card style={{ gap: space.l }}>
          <View style={{ flexDirection: 'row' }}>
            {([['Решено', s?.total], ['За неделю', s?.week], ['Сохранено', s?.saved]] as const).map(([k, v]) => (
              <View key={k} style={{ flex: 1 }}>
                {v === undefined ? <Skeleton width={40} height={30} /> : <Text v="display" style={{ fontVariant: ['tabular-nums'] }}>{v}</Text>}
                <Text v="small" tone="ink2">{k}</Text>
              </View>
            ))}
          </View>
          {s?.subjects.map((x) => (
            <View key={x.subject} accessible accessibilityLabel={`${subjectOf(x.subject).title}: ${x.count}`} style={{ gap: 5 }}>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text v="small">{subjectOf(x.subject).title}</Text><Text v="small" tone="ink2">{x.count}</Text></View>
              <View style={[styles.track, { backgroundColor: t.sunken }]}><View style={[styles.track, { backgroundColor: t.accent, width: `${(x.count / max) * 100}%` }]} /></View>
            </View>
          ))}
        </Card>

        <Card style={{ paddingVertical: space.xs }}>
          {me.data?.email
            ? <ListItem icon="mail" title={me.data.email} note="Решения доступны на всех ваших устройствах" />
            : <ListItem icon="user-plus" title="Создать аккаунт или войти" note="Чтобы не потерять решения при смене телефона" onPress={() => router.push('/account')} />}
          <ListItem icon="settings" title="Настройки" onPress={() => router.push('/settings')} />
          {me.data?.email ? <ListItem icon="log-out" title="Выйти" onPress={() => confirm({ title: 'Выйти из аккаунта?', text: 'Решения останутся в аккаунте и вернутся после входа.', confirm: 'Выйти', run: () => api.logout().then(reset, fail) })} /> : null}
          <ListItem icon="trash-2" danger title="Удалить профиль и данные" onPress={() => confirm({ title: 'Удалить профиль?', text: 'Все решения и данные профиля будут удалены с сервера без возможности восстановления.', confirm: 'Удалить', danger: true, run: () => api.deleteAccount().then(() => { reset(); toast('Профиль удалён'); }, fail) })} />
        </Card>
      </ScrollView>
    </Screen>
  );
}

function About({ user }: { user: User }) {
  const t = useTheme(), qc = useQueryClient(), [name, setName] = useState(user.name);
  const save = useMutation({ mutationFn: api.updateMe, onSuccess: (u) => qc.setQueryData(['me'], u), onError: (e) => toast(errorText(e), { icon: 'alert-circle' }) });
  const commit = () => { if (name.trim() !== user.name) save.mutate({ name: name.trim() }); };
  return (
    <Card style={{ gap: space.m }}>
      <TextInput value={name} onChangeText={setName} onBlur={commit} onSubmitEditing={commit} placeholder="Как вас зовут?" placeholderTextColor={t.ink3} maxLength={60} accessibilityLabel="Имя" style={[inputStyle(t), { fontFamily: font.semibold }]} />
      <Text v="small" tone="ink2">Класс</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: space.s }}>
        {[5, 6, 7, 8, 9, 10, 11].map((g) => <Chip key={g} title={String(g)} active={user.grade === g} onPress={() => save.mutate({ grade: user.grade === g ? null : g })} />)}
      </ScrollView>
    </Card>
  );
}

const styles = StyleSheet.create({ track: { height: 6, borderRadius: 3 } });
