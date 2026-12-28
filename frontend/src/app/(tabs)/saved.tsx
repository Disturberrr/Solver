import { router } from 'expo-router';
import { View } from 'react-native';

import { SolutionList } from '@/components/solution-list';
import { Button, Empty, Screen, Text } from '@/components/ui';
import { space } from '@/theme';

export default function Saved() {
  return (
    <Screen edges="top">
      <View style={{ paddingHorizontal: space.l, paddingTop: space.l }}><Text v="display" accessibilityRole="header">Сохранённые</Text></View>
      <View style={{ flex: 1 }}>
        <SolutionList query={{ saved: true }} empty={<Empty icon="bookmark" title="Пока ничего не сохранено" text="Нажмите на закладку рядом с решением, чтобы вернуться к нему перед контрольной." action={<Button title="Открыть историю" kind="secondary" onPress={() => router.navigate('/history')} />} />} />
      </View>
    </Screen>
  );
}
