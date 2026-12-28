import type { ErrorBoundaryProps } from 'expo-router';
import { Text, View } from 'react-native';

/** Тема и шрифты могли не загрузиться, поэтому здесь только системные стили. */
export function ErrorBoundary({ retry }: ErrorBoundaryProps) {
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 12, backgroundColor: '#F5F7F6' }}>
      <Text style={{ fontSize: 20, fontWeight: '600', color: '#13231F' }}>Экран не открылся</Text>
      <Text style={{ fontSize: 16, color: '#52645E', textAlign: 'center' }}>Ваши решения сохранены. Попробуйте открыть экран заново.</Text>
      <Text accessibilityRole="button" onPress={() => retry()} style={{ fontSize: 16, fontWeight: '600', color: '#0A7A69', padding: 12 }}>Открыть заново</Text>
    </View>
  );
}
