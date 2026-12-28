export interface ScreenSource {
  supported: boolean;
  /** Почему недоступно и что делать вместо этого */
  reason?: string;
  /** Показывает системный запрос. false — пользователь отказался. */
  start(on: { frame: (uri: string) => void; stop: () => void; beat: () => void }): Promise<boolean>;
  stop(): void;
  captureNow(): void;
  notify(title: string, body: string): void;
  /** Всплывающее уведомление с короткими ответами; null убирает его */
  answer(a: { title: string; body: string } | null): void;
  /** Удаляет кадр сразу после анализа */
  release(uri: string): void;
}
