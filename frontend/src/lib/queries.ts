import { type InfiniteData, QueryClient, useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './api';
import type { Page, SolutionCard } from './types';

// повторы выполняет сам api-клиент
export const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 30_000 }, mutations: { retry: false } } });

/** Смена профиля: открытые экраны загружаются заново, данные прежнего профиля не остаются. */
export function resetProfileData() {
  queryClient.removeQueries({ type: 'inactive' });
  return queryClient.resetQueries();
}

export function useSolutions(p: { q?: string; subject?: string; saved?: boolean; limit?: number }) {
  return useInfiniteQuery({
    queryKey: ['solutions', p],
    queryFn: ({ pageParam }) => api.list({ ...p, cursor: pageParam }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.nextCursor ?? undefined,
    placeholderData: (prev) => prev,
  });
}

export const useSolution = (id: string) => useQuery({ queryKey: ['solution', id], queryFn: () => api.get(id), staleTime: Infinity });

export function rememberSolution(card: SolutionCard) {
  queryClient.setQueryData(['solution', card.id], card);
  queryClient.invalidateQueries({ queryKey: ['solutions'] });
  queryClient.invalidateQueries({ queryKey: ['stats'] });
}

function patchLists(qc: QueryClient, f: (items: SolutionCard[]) => SolutionCard[]) {
  qc.setQueriesData<InfiniteData<Page>>({ queryKey: ['solutions'] }, (d) => d && { ...d, pages: d.pages.map((p) => ({ ...p, items: f(p.items) })) });
}

/** Звёздочка переключается мгновенно, при ошибке возвращается назад. */
export function useToggleSaved() {
  const qc = useQueryClient();
  const apply = (id: string, saved: boolean) => {
    qc.setQueryData<SolutionCard>(['solution', id], (c) => c && { ...c, saved });
    patchLists(qc, (items) => items.map((i) => (i.id === id ? { ...i, saved } : i)));
  };
  return useMutation({
    mutationFn: (c: SolutionCard) => api.setSaved(c.id, !c.saved),
    onMutate: (c) => apply(c.id, !c.saved),
    onError: (_e, c) => apply(c.id, c.saved),
    onSettled: () => { qc.invalidateQueries({ queryKey: ['solutions'] }); qc.invalidateQueries({ queryKey: ['stats'] }); },
  });
}

export function useRemoveSolution() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.remove(id),
    onSuccess: (_r, id) => {
      patchLists(qc, (items) => items.filter((i) => i.id !== id));
      qc.removeQueries({ queryKey: ['solution', id] });
      qc.invalidateQueries({ queryKey: ['solutions'] });
      qc.invalidateQueries({ queryKey: ['stats'] });
    },
  });
}
