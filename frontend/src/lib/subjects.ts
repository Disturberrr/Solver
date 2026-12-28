import type { FeatherName } from '@/components/icon';

export const SUBJECTS: Record<string, { title: string; icon: FeatherName }> = {
  mathematics: { title: 'Математика', icon: 'percent' },
  geometry: { title: 'Геометрия', icon: 'triangle' },
  physics: { title: 'Физика', icon: 'zap' },
  chemistry: { title: 'Химия', icon: 'droplet' },
  biology: { title: 'Биология', icon: 'feather' },
  informatics: { title: 'Информатика', icon: 'code' },
  languages: { title: 'Языки', icon: 'type' },
  history: { title: 'История', icon: 'book' },
  geography: { title: 'География', icon: 'globe' },
  other: { title: 'Другое', icon: 'file-text' },
};
export const subjectOf = (k: string) => SUBJECTS[k] ?? SUBJECTS.other;
