import { File } from 'expo-file-system';
import { PermissionsAndroid, Platform } from 'react-native';

import ScreenCapture from './native';
import type { ScreenSource } from './types';

let subs: { remove(): void }[] = [];
const clear = () => { subs.forEach((s) => s.remove()); subs = []; };

export const screenSource: ScreenSource = {
  supported: !!ScreenCapture,
  reason: Platform.OS === 'ios'
    ? 'iOS не разрешает приложениям анализировать экран других программ. Сделайте скриншот задания и импортируйте его.'
    : 'Захват экрана работает в установленной сборке приложения. Сейчас можно импортировать скриншот.',
  async start(on) {
    if (!ScreenCapture) return false;
    if (Platform.OS === 'android' && Number(Platform.Version) >= 33) await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS);
    clear();
    subs = [
      ScreenCapture.addListener('onFrame', (e) => on.frame(e.uri)),
      ScreenCapture.addListener('onBeat', () => on.beat()),
      ScreenCapture.addListener('onStop', () => { clear(); on.stop(); }),
    ];
    const ok = await ScreenCapture.startAsync().catch((e) => { clear(); throw e; });
    if (!ok) clear();
    return ok;
  },
  stop: () => void ScreenCapture?.stopAsync(),
  captureNow: () => ScreenCapture?.captureNow(),
  answer: (a) => ScreenCapture?.setAnswer(a?.title ?? '', a?.body ?? ''),
  notify: (title, body) => ScreenCapture?.setNotification(title, body),
  release: (uri) => { try { new File(uri).delete(); } catch { /* файл уже удалён сервисом */ } },
};
