import { useQuery, useQueryClient } from '@tanstack/react-query';
import Constants from 'expo-constants';
import { Platform, ScrollView, View } from 'react-native';

import { confirm } from '@/components/dialog';
import { ListItem, ToggleItem } from '@/components/list-item';
import { toast } from '@/components/toast';
import { Card, Chip, Header, Screen, Text } from '@/components/ui';
import { api, errorText } from '@/lib/api';
import { goBack } from '@/lib/nav';
import { updateSettings, useSettings } from '@/state/settings';
import { space } from '@/theme';

export default function Settings() {
  const s = useSettings(), qc = useQueryClient();
  const health = useQuery({ queryKey: ['health'], queryFn: api.health, staleTime: 0 });
  const h = health.data;
  const status = health.isLoading ? 'Проверяем…' : !h ? 'Сервер недоступен' : !h.engine ? 'Модуль решения недоступен' : h.ai ? 'Подключены все возможности' : 'Работают формулы и уравнения. Текстовые задачи требуют подключения ИИ на сервере';
  return (
    <Screen>
      <Header title="Настройки" onBack={goBack} />
      <ScrollView contentContainerStyle={{ padding: space.l, gap: space.l }}>
        <Card style={{ gap: space.m }}>
          <Text v="label">Оформление</Text>
          <View style={{ flexDirection: 'row', gap: space.s, flexWrap: 'wrap' }}>
            {([['light', 'Светлое'], ['dark', 'Тёмное'], ['system', 'Как в системе']] as const).map(([k, v]) => <Chip key={k} title={v} active={s.theme === k} onPress={() => updateSettings({ theme: k })} />)}
          </View>
        </Card>
        <Card style={{ paddingVertical: space.xs }}>
          <ToggleItem icon="edit-3" title="Проверять условие" note="Показывать распознанный текст перед решением" value={s.reviewFirst} onChange={(v) => updateSettings({ reviewFirst: v })} />
          {Platform.OS !== 'web' && <ToggleItem icon="smartphone" title="Вибрация" note="Лёгкий отклик при нажатиях" value={s.haptics} onChange={(v) => updateSettings({ haptics: v })} />}
        </Card>
        <Card style={{ paddingVertical: space.xs }}>
          <ListItem icon="server" title="Состояние сервиса" note={status} />
          <ListItem icon="shield" title="Приватность" note="Фото не сохраняются: после распознавания остаётся только текст задания и решение. Кадры экрана удаляются сразу после анализа. Для решения текст или снимок задания может отправляться сервису ИИ" />
          <ListItem icon="trash-2" danger title="Очистить историю" note="Сохранённые решения останутся" onPress={() => confirm({
            title: 'Очистить историю?', text: 'Все решения, кроме сохранённых, будут удалены без возможности восстановления.', confirm: 'Очистить', danger: true,
            run: () => api.clearHistory().then(() => { qc.invalidateQueries(); toast('История очищена'); }, (e) => toast(errorText(e), { icon: 'alert-circle' })),
          })} />
        </Card>
        <Text v="small" tone="ink3" center>AI Math Solver {Constants.expoConfig?.version}</Text>
      </ScrollView>
    </Screen>
  );
}
