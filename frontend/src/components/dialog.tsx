import { Modal, Pressable, StyleSheet, View } from 'react-native';

import { createStore } from '@/state/store';
import { radius, space, useTheme } from '@/theme';
import { Button, Text } from './ui';

interface Ask { title: string; text: string; confirm: string; danger?: boolean; run: () => void }
const store = createStore<{ ask: Ask | null }>({ ask: null });

/** Подтверждение необратимых действий. Alert.alert в браузере не работает, поэтому свой диалог. */
export const confirm = (ask: Ask) => store.set({ ask });

export function DialogHost() {
  const { ask } = store.useValue(), t = useTheme();
  const close = () => store.set({ ask: null });
  return (
    <Modal visible={!!ask} transparent animationType="fade" onRequestClose={close}>
      <Pressable accessibilityLabel="Закрыть" style={styles.back} onPress={close}>
        <Pressable accessibilityRole="none" style={[styles.box, { backgroundColor: t.surface }]}>
          <Text v="title">{ask?.title}</Text>
          <Text tone="ink2">{ask?.text}</Text>
          <View style={styles.row}>
            <Button title="Отмена" kind="ghost" onPress={close} style={{ flex: 1 }} />
            <Button title={ask?.confirm ?? ''} kind={ask?.danger ? 'danger' : 'primary'} onPress={() => { const run = ask?.run; close(); run?.(); }} style={{ flex: 1 }} />
          </View>
        </Pressable>
      </Pressable>
    </Modal>
  );
}

const styles = StyleSheet.create({
  back: { flex: 1, backgroundColor: 'rgba(10,24,20,0.45)', alignItems: 'center', justifyContent: 'center', padding: space.xl },
  box: { width: '100%', maxWidth: 400, borderRadius: radius.l, padding: space.xl, gap: space.m },
  row: { flexDirection: 'row', gap: space.s, marginTop: space.s },
});
