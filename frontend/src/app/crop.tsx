import { Image } from 'expo-image';
import { Redirect, router } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import Animated, { FadeIn, ZoomIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { SelectionFrame, useFrame } from '@/components/frame';
import { toast } from '@/components/toast';
import { Button, IconButton, Press, Text } from '@/components/ui';
import { api } from '@/lib/api';
import { haptic } from '@/lib/feedback';
import { cropTo, prepare, rotate } from '@/lib/image';
import { goBack } from '@/lib/nav';
import type { Region } from '@/lib/types';
import { getCapture, newAttempt, type Picture, type Rect, setCapture, useCapture } from '@/state/capture';

const WHITE = '#FFFFFF', PAD = 20;

export default function Crop() {
  const { picture } = useCapture();
  return picture ? <Editor key={picture.uri} original={picture} /> : <Redirect href="/" />;
}

function Editor({ original }: { original: Picture }) {
  const i = useSafeAreaInsets(), frame = useFrame();
  const [pic, setPic] = useState<Picture | null>(null), [found, setFound] = useState<{ uri: string; regions: Region[] } | null>(null);
  const [busy, setBusy] = useState(false), [stage, setStage] = useState({ width: 0, height: 0 });
  const initial = useRef(getCapture().frame);
  const searching = !!pic && found?.uri !== pic.uri, regions = searching || !found ? [] : found.regions;

  // изображение вписывается в экран целиком; рамка ограничена его границами
  const area = useMemo<Rect | null>(() => {
    if (!pic || !stage.width) return null;
    const s = Math.min((stage.width - PAD * 2) / pic.width, (stage.height - PAD * 2) / pic.height);
    const width = pic.width * s, height = pic.height * s;
    return { x: (stage.width - width) / 2, y: (stage.height - height) / 2, width, height };
  }, [pic, stage.width, stage.height]);

  useEffect(() => {
    let live = true;
    prepare(original).then((p) => live && setPic(p), () => { if (live) { toast('Не удалось открыть изображение.', { icon: 'alert-circle' }); goBack(); } });
    return () => { live = false; };
  }, [original]);

  useEffect(() => {
    if (!area) return;
    const f = initial.current ?? { x: 0.03, y: 0.03, width: 0.94, height: 0.94 };
    frame.to({ x: area.x + f.x * area.width, y: area.y + f.y * area.height, width: f.width * area.width, height: f.height * area.height });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- рамка стабильна, реагируем только на смену области
  }, [area]);

  useEffect(() => {
    if (!pic) return;
    const abort = new AbortController();
    const done = (list: Region[]) => { if (!abort.signal.aborted) setFound({ uri: pic.uri, regions: list }); };
    // подсветка необязательна: при ошибке рамку можно поставить вручную
    api.detect(pic.uri, abort.signal).then((r) => done(r.regions.filter((q) => q.box)), () => done([]));
    return () => abort.abort();
  }, [pic]);

  const place = (b: number[], pad = 0.012): Rect => {
    const x = Math.max(0, b[0] - pad), y = Math.max(0, b[1] - pad);
    return { x: area!.x + x * area!.width, y: area!.y + y * area!.height, width: (Math.min(1, b[2] + pad) - x) * area!.width, height: (Math.min(1, b[3] + pad) - y) * area!.height };
  };

  async function turn() {
    if (!pic) return;
    setBusy(true);
    initial.current = null;
    try { setPic(await rotate(pic)); } catch { toast('Не удалось повернуть снимок.', { icon: 'alert-circle' }); } finally { setBusy(false); }
  }

  async function solve() {
    if (!pic || !area) return;
    setBusy(true);
    try {
      const r = frame.read();
      const crop = await cropTo(pic, { x: (r.x - area.x) / area.width, y: (r.y - area.y) / area.height, width: r.width / area.width, height: r.height / area.height });
      newAttempt();
      setCapture({ crop, text: '', problems: [] });
      router.push('/processing');
    } catch {
      toast('Не удалось обрезать снимок. Попробуйте ещё раз.', { icon: 'alert-circle' });
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={{ flex: 1, backgroundColor: '#07120F', paddingTop: i.top }}>
      <View style={styles.bar}>
        <IconButton name="arrow-left" label="Переснять" color={WHITE} onPress={goBack} />
        <Text v="label" style={{ color: WHITE }}>Выделите задание</Text>
        <IconButton name="rotate-cw" label="Повернуть" color={WHITE} disabled={busy || !pic} onPress={turn} />
      </View>
      <View style={{ flex: 1 }} onLayout={(e) => setStage(e.nativeEvent.layout)}>
        {pic && area ? (
          <>
            <Animated.View key={pic.uri} entering={FadeIn.duration(200)} style={{ position: 'absolute', left: area.x, top: area.y, width: area.width, height: area.height }}>
              <Image source={{ uri: pic.uri }} style={{ flex: 1 }} contentFit="fill" accessibilityLabel="Снимок задания" />
            </Animated.View>
            <SelectionFrame frame={frame} area={area} />
            {regions.length > 1 && regions.map((r, k) => {
              const b = place(r.box!);
              return (
                <Animated.View key={k} entering={ZoomIn.delay(k * 60).duration(220)} style={{ position: 'absolute', left: Math.max(2, b.x - 14), top: b.y + b.height / 2 - 18 }}>
                  <Press accessibilityLabel={`Выделить задание ${k + 1}: ${r.text}`} hitSlop={6} onPress={() => { haptic.tap(); frame.to(b, true); }} style={styles.badge}><Text v="label" maxFontSizeMultiplier={1} style={{ color: WHITE }}>{k + 1}</Text></Press>
                </Animated.View>
              );
            })}
          </>
        ) : <ActivityIndicator color={WHITE} style={{ flex: 1 }} />}
      </View>
      <View style={[styles.bottom, { paddingBottom: i.bottom + 16 }]}>
        <Text v="small" center style={{ color: '#C9D8D3', minHeight: 20 }}>
          {searching ? 'Ищем задания на снимке…' : regions.length > 1 ? 'Нажмите на номер, чтобы выделить одно задание' : 'Потяните за уголки, чтобы изменить область'}
        </Text>
        <Button title="Решить" icon="check" loading={busy} disabled={!pic} onPress={solve} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { height: 56, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 8 },
  bottom: { paddingHorizontal: 20, paddingTop: 12, gap: 12, width: '100%', maxWidth: 520, alignSelf: 'center' },
  badge: { width: 36, height: 36, borderRadius: 18, backgroundColor: '#0A7A69', borderWidth: 2, borderColor: WHITE, alignItems: 'center', justifyContent: 'center' },
});
