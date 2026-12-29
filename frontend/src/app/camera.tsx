import { CameraView, useCameraPermissions } from 'expo-camera';
import { router, useIsFocused } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Linking, Platform, StyleSheet, View } from 'react-native';
import Animated, { FadeIn, useAnimatedStyle, useSharedValue, withSequence, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { SelectionFrame, useFrame } from '@/components/frame';
import { toast } from '@/components/toast';
import { Button, Empty, Header, IconButton, Press, Screen, Text } from '@/components/ui';
import { haptic } from '@/lib/feedback';
import { goBack } from '@/lib/nav';
import { pickFromGallery } from '@/lib/pick';
import { setCapture } from '@/state/capture';

const WHITE = '#FFFFFF', GLASS = 'rgba(8,20,17,0.5)';

export default function Camera() {
  const [permission, ask] = useCameraPermissions();
  const asked = useRef(false);
  const [mountError, setMountError] = useState(false), [answered, setAnswered] = useState(false);
  useEffect(() => {
    if (permission && !permission.granted && permission.canAskAgain && !asked.current) {
      asked.current = true;
      ask().catch(() => setMountError(true)).finally(() => setAnswered(true));
    }
  }, [permission, ask]);

  if (permission?.granted && !mountError) return <Live onFail={() => setMountError(true)} />;
  const waiting = !permission || (!answered && permission.canAskAgain && !mountError);
  return (
    <Screen>
      <Header back="x" onBack={goBack} />
      {waiting ? <View style={{ flex: 1, justifyContent: 'center' }}><ActivityIndicator /></View> : (
        <Empty icon="camera-off" title={mountError ? 'Камера не найдена' : 'Нет доступа к камере'}
          text={mountError ? 'Подключите камеру или выберите готовое фото задания.' : Platform.OS === 'web' ? 'Разрешите доступ к камере в адресной строке браузера или выберите готовое фото.' : 'Разрешите доступ, чтобы снимать задания. Можно также выбрать готовое фото.'}
          action={<View style={{ gap: 10 }}>
            <Button title="Выбрать фото" icon="image" onPress={() => pickFromGallery(true)} />
            {!mountError && <Button title={permission?.canAskAgain ? 'Разрешить камеру' : 'Открыть настройки'} kind="secondary" onPress={() => { if (permission?.canAskAgain || Platform.OS === 'web') ask().catch(() => setMountError(true)); else Linking.openSettings(); }} />}
          </View>} />
      )}
    </Screen>
  );
}

function Live({ onFail }: { onFail: () => void }) {
  const cam = useRef<CameraView>(null), focused = useIsFocused(), i = useSafeAreaInsets();
  const [size, setSize] = useState({ width: 0, height: 0 }), [ready, setReady] = useState(false), [busy, setBusy] = useState(false), [torch, setTorch] = useState(false);
  const frame = useFrame(), flash = useSharedValue(0);
  const blink = useAnimatedStyle(() => ({ opacity: flash.get() }));
  // при уходе с экрана камера выключается, после возврата ждём её готовности заново
  useEffect(() => () => setReady(false), [focused]);

  const layout = (width: number, height: number) => {
    setSize({ width, height });
    const w = Math.min(width - 48, 460), h = Math.min(150, height * 0.24);
    frame.to({ x: (width - w) / 2, y: height * 0.27, width: w, height: h });
  };

  async function shoot() {
    if (!ready || busy) return;
    setBusy(true);
    haptic.shutter();
    flash.set(withSequence(withTiming(0.7, { duration: 60 }), withTiming(0, { duration: 180 })));
    try {
      const p = await cam.current!.takePictureAsync({ quality: 0.9, exif: false, shutterSound: false });
      // превью заполняет экран с обрезкой краёв, поэтому переводим рамку в доли полного кадра
      const s = Math.max(size.width / p.width, size.height / p.height);
      const ox = (p.width * s - size.width) / 2, oy = (p.height * s - size.height) / 2, r = frame.read();
      setCapture({ picture: { uri: p.uri, width: p.width, height: p.height }, source: 'camera',
        frame: { x: (r.x + ox) / (p.width * s), y: (r.y + oy) / (p.height * s), width: r.width / (p.width * s), height: r.height / (p.height * s) } });
      router.push('/crop');
    } catch {
      toast('Не удалось сделать снимок. Попробуйте ещё раз.', { icon: 'alert-circle' });
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={{ flex: 1, backgroundColor: '#07120F' }} onLayout={(e) => layout(e.nativeEvent.layout.width, e.nativeEvent.layout.height)}>
      {focused && <Animated.View entering={FadeIn.duration(350)} style={StyleSheet.absoluteFill}><CameraView ref={cam} style={StyleSheet.absoluteFill} facing="back" autofocus="off" enableTorch={torch} onCameraReady={() => setReady(true)} onMountError={onFail} /></Animated.View>}
      {size.width > 0 && <SelectionFrame frame={frame} area={{ x: 12, y: i.top + 64, width: size.width - 24, height: size.height - i.top - i.bottom - 64 - 170 }} />}
      <View style={[styles.top, { top: i.top + 8 }]}>
        <IconButton name="x" label="Закрыть камеру" color={WHITE} bg={GLASS} onPress={goBack} />
        <Text v="label" center style={{ color: WHITE, flex: 1 }}>Поместите задание в рамку</Text>
        {Platform.OS === 'web' ? <View style={{ width: 44 }} /> : <IconButton name={torch ? 'zap' : 'zap-off'} label={torch ? 'Выключить фонарик' : 'Включить фонарик'} color={WHITE} bg={GLASS} onPress={() => setTorch(!torch)} />}
      </View>
      <View style={[styles.bottom, { paddingBottom: i.bottom + 28 }]}>
        <Side icon="image" title="Галерея" onPress={() => pickFromGallery()} />
        <Press quiet onPress={shoot} disabled={!ready || busy} accessibilityLabel="Сделать снимок" style={styles.shutter}><View style={styles.core}>{busy && <ActivityIndicator color={WHITE} />}</View></Press>
        <Side icon="edit-3" title="Ввести" onPress={() => { setCapture({ text: '', problems: [], crop: null, source: 'manual' }); router.push('/review'); }} />
      </View>
      <Animated.View style={[StyleSheet.absoluteFill, { backgroundColor: WHITE, pointerEvents: 'none' }, blink]} />
    </View>
  );
}

function Side({ icon, title, onPress }: { icon: 'image' | 'edit-3'; title: string; onPress: () => void }) {
  return <View style={{ width: 84, alignItems: 'center', gap: 4 }}><IconButton name={icon} label={title} color={WHITE} bg={GLASS} onPress={onPress} /><Text v="small" style={{ color: WHITE }}>{title}</Text></View>;
}

const styles = StyleSheet.create({
  top: { position: 'absolute', left: 12, right: 12, flexDirection: 'row', alignItems: 'center' },
  bottom: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 28 },
  shutter: { width: 84, height: 84, borderRadius: 42, borderWidth: 4, borderColor: WHITE, padding: 5 },
  core: { flex: 1, borderRadius: 40, backgroundColor: '#12A68E', alignItems: 'center', justifyContent: 'center' },
});
