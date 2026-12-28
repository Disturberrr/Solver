import { type NativeModule, requireOptionalNativeModule } from 'expo';

type Events = { onFrame: (e: { uri: string }) => void; onStop: () => void; onBeat: () => void };
declare class ScreenCaptureModule extends NativeModule<Events> {
  /** false — пользователь отказал в системном диалоге */
  startAsync(): Promise<boolean>;
  stopAsync(): Promise<void>;
  captureNow(): void;
  setNotification(title: string, body: string): void;
  /** Пустой title убирает уведомление с ответами */
  setAnswer(title: string, body: string): void;
}

/** null на iOS, в вебе и в Expo Go, где модуля нет. */
export default requireOptionalNativeModule<ScreenCaptureModule>('ScreenCapture');
