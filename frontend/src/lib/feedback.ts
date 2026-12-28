import * as Haptics from 'expo-haptics';
import { Platform } from 'react-native';

import { getSettings } from '@/state/settings';

const run = (f: () => Promise<void>) => {
  if (Platform.OS !== 'web' && getSettings().haptics) f().catch(() => {});
};
export const haptic = {
  tap: () => run(() => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light)),
  shutter: () => run(() => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium)),
  success: () => run(() => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)),
  error: () => run(() => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error)),
};
