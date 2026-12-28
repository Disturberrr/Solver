import type { ReactElement } from 'react';
import { ActivityIndicator, FlatList, RefreshControl, View } from 'react-native';

import { api, errorText } from '@/lib/api';
import { useRemoveSolution, useSolutions } from '@/lib/queries';
import { space, useTheme } from '@/theme';
import { confirm } from './dialog';
import { RowSkeleton, SolutionRow } from './solution-row';
import { toast } from './toast';
import { Button, Empty } from './ui';

type Query = Parameters<typeof api.list>[0];

export function SolutionList({ query, empty }: { query: Query; empty: ReactElement }) {
  const t = useTheme(), q = useSolutions(query), remove = useRemoveSolution();
  const items = q.data?.pages.flatMap((p) => p.items) ?? [];
  if (q.isLoading) return <View style={{ padding: space.l, gap: space.m }}>{[1, 2, 3, 4].map((i) => <RowSkeleton key={i} />)}</View>;
  if (q.isError && !items.length) return <Empty icon="wifi-off" title="Не удалось загрузить" text={errorText(q.error)} action={<Button title="Повторить" kind="secondary" onPress={() => q.refetch()} />} />;
  return (
    <FlatList
      data={items}
      keyExtractor={(i) => i.id}
      renderItem={({ item }) => (
        <SolutionRow item={item} onDelete={() => confirm({
          title: 'Удалить решение?', text: 'Оно исчезнет из истории и сохранённых. Вернуть его будет нельзя.', confirm: 'Удалить', danger: true,
          run: () => remove.mutate(item.id, { onError: (e) => toast(errorText(e), { icon: 'alert-circle' }) }),
        })} />
      )}
      contentContainerStyle={{ padding: space.l, gap: space.m, flexGrow: 1 }}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
      onEndReached={() => { if (q.hasNextPage && !q.isFetchingNextPage) q.fetchNextPage(); }}
      onEndReachedThreshold={0.4}
      refreshControl={<RefreshControl refreshing={q.isRefetching && !q.isFetchingNextPage} onRefresh={() => void q.refetch()} tintColor={t.accent} />}
      ListEmptyComponent={empty}
      ListFooterComponent={q.isFetchingNextPage ? <ActivityIndicator color={t.accent} style={{ margin: space.l }} /> : undefined}
    />
  );
}
