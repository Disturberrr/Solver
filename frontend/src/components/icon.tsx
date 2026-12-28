import Feather from '@expo/vector-icons/Feather';
import type { ComponentProps } from 'react';

export type FeatherName = ComponentProps<typeof Feather>['name'];

/** Иконки декоративны: подпись для экранного диктора всегда у кнопки. */
export const Icon = (p: { name: FeatherName; size?: number; color: string }) => <Feather name={p.name} size={p.size ?? 22} color={p.color} aria-hidden />;
