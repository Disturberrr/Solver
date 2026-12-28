import { router, useNavigation } from 'expo-router';
import { CommonActions } from 'expo-router/react-navigation';
import { useCallback } from 'react';

/** Назад, а при прямом открытии ссылки — на главный экран. */
export const goBack = () => (router.canGoBack() ? router.back() : router.replace('/'));

/**
 * Закрывает шаги сканирования и открывает ответ, чтобы «Назад» вело на главный экран.
 * Одно действие вместо dismissAll + push: в браузере dismissAll асинхронный и отменял следующий за ним переход.
 */
export function useFinishFlow() {
  const navigation = useNavigation();
  return useCallback((id: string) => {
    const state = navigation.getState(), tabs = state?.routes.find((r) => r.name === '(tabs)');
    if (!state || !tabs) return router.replace(`/answer/${id}`); // страницу открыли по прямой ссылке
    navigation.dispatch(CommonActions.reset({ ...state, index: 1, routes: [tabs, { name: 'answer/[id]', params: { id } }] } as Parameters<typeof CommonActions.reset>[0]));
  }, [navigation]);
}
