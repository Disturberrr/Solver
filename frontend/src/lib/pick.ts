import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';

import { toast } from '@/components/toast';
import { setCapture } from '@/state/capture';

/** Системный выбор фото не требует доступа ко всей галерее. */
export async function pickFromGallery(replace = false) {
  try {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 1, exif: false });
    if (r.canceled) return;
    const a = r.assets[0];
    setCapture({ picture: { uri: a.uri, width: a.width, height: a.height }, frame: null, source: 'gallery' });
    if (replace) router.replace('/crop');
    else router.push('/crop');
  } catch {
    toast('Не удалось открыть изображение. Попробуйте другое.', { icon: 'alert-circle' });
  }
}
