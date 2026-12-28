import { router } from 'expo-router';

import { Button, Empty, Screen } from '@/components/ui';

export default function NotFound() {
  return <Screen><Empty icon="compass" title="Страница не найдена" text="Возможно, ссылка устарела." action={<Button title="На главную" onPress={() => router.replace('/')} />} /></Screen>;
}
