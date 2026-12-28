import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';

import type { Picture, Rect } from '@/state/capture';

const MAX = 1800;

async function save(ctx: ReturnType<typeof ImageManipulator.manipulate>, compress: number): Promise<Picture> {
  const img = await ctx.renderAsync();
  const r = await img.saveAsync({ compress, format: SaveFormat.JPEG });
  return { uri: r.uri, width: r.width, height: r.height };
}

/** Уменьшаем снимок до размера, достаточного для распознавания: быстрее загрузка и меньше трафика. */
export function prepare(p: Picture): Promise<Picture> {
  const ctx = ImageManipulator.manipulate(p.uri);
  if (Math.max(p.width, p.height) > MAX) ctx.resize(p.width >= p.height ? { width: MAX } : { height: MAX });
  return save(ctx, 0.85);
}

export const rotate = (p: Picture) => save(ImageManipulator.manipulate(p.uri).rotate(90), 0.92);

/** r — в долях изображения */
export function cropTo(p: Picture, r: Rect): Promise<Picture> {
  const originX = Math.max(0, Math.round(r.x * p.width)), originY = Math.max(0, Math.round(r.y * p.height));
  const width = Math.max(16, Math.min(p.width - originX, Math.round(r.width * p.width)));
  const height = Math.max(16, Math.min(p.height - originY, Math.round(r.height * p.height)));
  return save(ImageManipulator.manipulate(p.uri).crop({ originX, originY, width, height }), 0.85);
}
