import type { ReactNode } from 'react';
import { Switch, View } from 'react-native';

import { space, useTheme } from '@/theme';
import { type FeatherName, Icon } from './icon';
import { Press, Text } from './ui';

export function ListItem({ icon, title, note, onPress, danger, right }: { icon: FeatherName; title: string; note?: string; onPress?: () => void; danger?: boolean; right?: ReactNode }) {
  const t = useTheme();
  const body = (
    <>
      <Icon name={icon} size={20} color={danger ? t.danger : t.ink2} />
      <View style={{ flex: 1 }}>
        <Text v="label" tone={danger ? 'danger' : 'ink'}>{title}</Text>
        {note ? <Text v="small" tone="ink3">{note}</Text> : null}
      </View>
      {right ?? (onPress ? <Icon name="chevron-right" size={18} color={t.ink3} /> : null)}
    </>
  );
  const style = { flexDirection: 'row', alignItems: 'center', gap: space.m, minHeight: 56, paddingVertical: space.s } as const;
  return onPress ? <Press onPress={onPress} accessibilityLabel={title} style={style}>{body}</Press> : <View style={style}>{body}</View>;
}

export function ToggleItem(p: { icon: FeatherName; title: string; note?: string; value: boolean; onChange: (v: boolean) => void }) {
  const t = useTheme();
  return <ListItem icon={p.icon} title={p.title} note={p.note} right={
    <Switch value={p.value} onValueChange={p.onChange} accessibilityLabel={p.title} trackColor={{ true: t.accent, false: t.sunken }} thumbColor="#FFFFFF" {...({ activeThumbColor: '#FFFFFF' } as object)} />} />;
}
