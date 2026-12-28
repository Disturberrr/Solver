import { useState } from 'react';
import { ActivityIndicator, ScrollView, View } from 'react-native';
import Animated, { FadeInDown } from 'react-native-reanimated';

import { type FeatherName, Icon } from '@/components/icon';
import { ListItem, ToggleItem } from '@/components/list-item';
import { Trainer } from '@/components/trainer';
import { Button, Card, Header, Notice, Press, Screen, Text } from '@/components/ui';
import { goBack } from '@/lib/nav';
import { pickFromGallery } from '@/lib/pick';
import { analyzeNow, setScreenAnswers, setScreenPictures, startSession, stopSession, useScreenSession } from '@/screen-share/session';
import { screenSource } from '@/screen-share/source';
import { useSettings } from '@/state/settings';
import { space, useTheme } from '@/theme';

export default function ScreenShare() {
  const s = useScreenSession();
  return (
    <Screen>
      <Header title="Задания с экрана" onBack={goBack} />
      <ScrollView contentContainerStyle={{ padding: space.l, gap: space.l }} keyboardShouldPersistTaps="handled">
        {!screenSource.supported ? <Unsupported /> : s.active ? <Active /> : <Intro />}
      </ScrollView>
    </Screen>
  );
}

function Unsupported() {
  return (
    <>
      <Text v="title">Импортируйте скриншот</Text>
      <Notice tone="accent" icon="info">{screenSource.reason!}</Notice>
      <Button title="Выбрать скриншот" icon="image" onPress={() => pickFromGallery()} />
    </>
  );
}

function AnswersToggle() {
  const { screenAnswers, screenPictures } = useSettings();
  return (
    <>
      <ToggleItem icon="bell" title="Ответы в уведомлении" note="Кратко и по порядку, сверху экрана. Текст с экрана отправляется ИИ" value={screenAnswers} onChange={setScreenAnswers} />
      {screenAnswers && <ToggleItem icon="image" title="Рисунки и карикатуры" note="Рисунок рядом с заданием отправляется ИИ. Не включайте, если на экране личные фото" value={screenPictures} onChange={setScreenPictures} />}
    </>
  );
}

function Intro() {
  const s = useScreenSession();
  return (
    <>
      <View style={{ gap: space.s }}>
        <Text v="title">Разбор тренировочных заданий</Text>
        <Text tone="ink2">Покажите приложению окно с учебным материалом. Оно найдёт задание, даст подсказку и проверит ваш ответ.</Text>
      </View>
      <Card style={{ paddingVertical: space.xs }}>
        <ListItem icon="eye" title="Вы выбираете, что показать" note="Система спросит разрешение. Остановить можно в любой момент" />
        <ListItem icon="shield" title="Кадры не сохраняются" note="Кадры с паролями, картами и сообщениями, которые мы распознали, удаляются без анализа. Лучше показывать только окно с заданием" />
        <ListItem icon="slash" title="Не для контрольных" note="Это проверяет сервер: если на экране оцениваемая работа, ответы и подсказки отключаются" />
      </Card>
      <Card style={{ paddingVertical: space.xs }}><AnswersToggle /></Card>
      {s.message ? <Notice>{s.message}</Notice> : null}
      <Button title="Показать экран" icon="monitor" loading={s.status === 'starting'} onPress={startSession} />
      <Button title="Импортировать скриншот" icon="image" kind="ghost" onPress={() => pickFromGallery()} />
    </>
  );
}

const STATUS: Record<string, [FeatherName, string]> = {
  looking: ['search', 'Ищем задания'], analyzing: ['search', 'Смотрим на экран'], found: ['check-circle', 'Задание найдено'], empty: ['search', 'Заданий на экране пока нет'],
  private: ['shield', 'Личные данные на экране'], assessed: ['slash', 'Подсказки отключены'], error: ['alert-circle', 'Не удалось проверить экран'],
};

function Active() {
  const t = useTheme(), s = useScreenSession(), [open, setOpen] = useState<string | null>(null);
  const [icon, title] = STATUS[s.status] ?? STATUS.looking;
  return (
    <>
      <Card style={{ gap: space.m }}>
        <View accessibilityLiveRegion="polite" style={{ flexDirection: 'row', alignItems: 'center', gap: space.m, minHeight: 44 }}>
          {s.status === 'analyzing' ? <ActivityIndicator color={t.accent} /> : <Icon name={icon} color={s.status === 'error' ? t.danger : t.accentInk} />}
          <View style={{ flex: 1 }}><Text v="heading">{title}</Text><Text v="small" tone="ink2">{s.message || 'Экран виден приложению, пока вы не остановите показ'}</Text></View>
        </View>
        <View style={{ flexDirection: 'row', gap: space.s }}>
          <Button title="Обновить" icon="refresh-cw" kind="secondary" disabled={s.status === 'analyzing'} onPress={analyzeNow} style={{ flex: 1, paddingHorizontal: 8 }} />
          <Button title="Остановить" icon="square" kind="danger" onPress={stopSession} style={{ flex: 1, paddingHorizontal: 8 }} />
        </View>
      </Card>
      <Card style={{ paddingVertical: space.xs }}><AnswersToggle /></Card>
      {s.answers.length ? <Card style={{ gap: space.s }}><Text v="heading">Ответы</Text>{s.answers.map((a, i) => <Text key={i} selectable>{a}</Text>)}</Card> : null}
      {s.tasks.map((q) => (
        <Animated.View key={q.text} entering={FadeInDown.duration(240)}>
          <Card style={{ gap: space.m, borderWidth: 1.5, borderColor: open === q.text ? t.accent : 'transparent' }}>
            <Press onPress={() => setOpen(open === q.text ? null : q.text)} accessibilityState={{ expanded: open === q.text }} style={{ flexDirection: 'row', alignItems: 'center', gap: space.m, minHeight: 32 }}>
              <Text style={{ flex: 1 }} v="label">{q.text}</Text>
              <Icon name={open === q.text ? 'chevron-up' : 'chevron-down'} color={t.ink3} />
            </Press>
            {open === q.text && <Trainer text={q.text} />}
          </Card>
        </Animated.View>
      ))}
    </>
  );
}
