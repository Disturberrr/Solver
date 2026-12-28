import { Image } from 'expo-image';
import { Redirect, router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import Animated, { FadeIn, FadeOut } from 'react-native-reanimated';

import { Icon } from '@/components/icon';
import { Paper } from '@/components/paper';
import { ScanLine } from '@/components/scan-line';
import { Button, Header, Screen, Skeleton, Text } from '@/components/ui';
import { api, ApiError } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { goBack, useFinishFlow } from '@/lib/nav';
import { rememberSolution } from '@/lib/queries';
import { getCapture, newAttempt, setCapture, useCapture } from '@/state/capture';
import { getSettings } from '@/state/settings';
import { radius, space, useTheme } from '@/theme';

export default function Processing() {
  const c = useCapture();
  return c.crop || c.text ? <Work /> : <Redirect href="/" />;
}

function Work() {
  const t = useTheme(), finishFlow = useFinishFlow(), { crop, text } = useCapture();
  const [stage, setStage] = useState<'read' | 'solve'>(text ? 'solve' : 'read'), [error, setError] = useState<ApiError | null>(null), [run, setRun] = useState(0);

  useEffect(() => {
    const abort = new AbortController();
    (async () => {
      const c = getCapture();
      let question = c.text;
      if (!question) {
        setStage('read');
        const r = await api.recognize(c.crop!.uri, abort.signal);
        const sure = r.problems.length === 1 && r.problems[0].confidence >= 0.8;
        setCapture({ problems: r.problems });
        if (!sure || getSettings().reviewFirst) return router.replace('/review');
        question = r.problems[0].text;
        setCapture({ text: question });
      }
      setStage('solve');
      const card = await api.solve(question, c.source, getCapture().attempt || newAttempt(), abort.signal);
      if (abort.signal.aborted) return;
      rememberSolution(card);
      haptic.success();
      finishFlow(card.id);
    })().catch((e) => {
      if (abort.signal.aborted) return;
      haptic.error();
      setError(e instanceof ApiError ? e : new ApiError('unknown', 'Что-то пошло не так. Попробуйте ещё раз.'));
    });
    return () => abort.abort();
  }, [run, finishFlow]);

  const edit = () => router.replace('/review');
  return (
    <Screen>
      <Header back="x" onBack={goBack} />
      <ScrollView contentContainerStyle={styles.page}>
        <View style={[styles.source, { backgroundColor: t.sunken }]}>
          {crop ? <Image source={{ uri: crop.uri }} style={{ width: '100%', aspectRatio: Math.min(4, Math.max(1, crop.width / crop.height)) }} contentFit="contain" accessibilityLabel="Выделенное задание" />
            : <Text center style={{ padding: space.xl }} numberOfLines={5}>{text}</Text>}
          {!error && <ScanLine color={t.accent} duration={1300} />}
        </View>
        {error ? (
          <Animated.View entering={FadeIn.duration(200)} style={{ gap: space.m, alignItems: 'center' }}>
            <Icon name={error.code === 'network' ? 'wifi-off' : 'alert-circle'} size={30} color={t.danger} />
            <Text center style={{ maxWidth: 380 }}>{error.message}</Text>
            <View style={{ alignSelf: 'stretch', gap: space.s, marginTop: space.m }}>
              {error.retryable && <Button title="Повторить" icon="refresh-cw" onPress={() => { setError(null); setRun(run + 1); }} />}
              <Button title={text ? 'Изменить условие' : 'Ввести вручную'} icon="edit-3" kind={error.retryable ? 'secondary' : 'primary'} onPress={edit} />
              {crop && !error.retryable && <Button title="Выделить заново" kind="ghost" onPress={goBack} />}
            </View>
          </Animated.View>
        ) : (
          <View style={{ gap: space.l }}>
            <Animated.View key={stage} entering={FadeIn.duration(200)} exiting={FadeOut.duration(120)} accessibilityLiveRegion="polite"><Text v="title" center>{stage === 'read' ? 'Читаем условие' : 'Решаем'}</Text></Animated.View>
            <Paper style={{ padding: space.xl, paddingLeft: 48, gap: space.m }}><Skeleton width="35%" height={12} /><Skeleton width="70%" height={34} /></Paper>
            <Skeleton width="90%" /><Skeleton width="65%" />
          </View>
        )}
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  page: { padding: space.l, gap: space.xl, flexGrow: 1 },
  source: { borderRadius: radius.l, overflow: 'hidden' },
});
