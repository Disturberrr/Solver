import type { ScreenSource } from './types';

// Сетка мелкая, а сравнение — по числу изменившихся клеток: смена текста на белом фоне почти не меняет среднюю яркость.
const PRINT = 64, CELL_DIFF = 6, MIN_CELLS = 5, INTERVAL = 2000, MAX = 1800;
let stream: MediaStream | null = null, video: HTMLVideoElement | null = null, timer: ReturnType<typeof setInterval> | undefined;
let last: number[] | null = null, handlers: { frame: (uri: string) => void; stop: () => void; beat: () => void } | null = null;

const canvas = (w: number, h: number) => Object.assign(document.createElement('canvas'), { width: w, height: h });

/** Кадр отдаётся, только если экран заметно изменился: меньше запросов и меньше лишних данных. */
function grab(force = false) {
  if (!video?.videoWidth || !handlers) return;
  const small = canvas(PRINT, PRINT), c = small.getContext('2d', { willReadFrequently: true })!;
  c.imageSmoothingQuality = 'high';
  c.drawImage(video, 0, 0, PRINT, PRINT);
  const d = c.getImageData(0, 0, PRINT, PRINT).data;
  const now = Array.from({ length: PRINT * PRINT }, (_, i) => (d[i * 4] * 3 + d[i * 4 + 1] * 6 + d[i * 4 + 2]) / 10);
  const changed = last ? now.filter((v, i) => Math.abs(v - last![i]) > CELL_DIFF).length : Infinity;
  if (!force && changed < MIN_CELLS) return;
  last = now;
  const k = Math.min(1, MAX / Math.max(video.videoWidth, video.videoHeight));
  const full = canvas(Math.round(video.videoWidth * k), Math.round(video.videoHeight * k));
  full.getContext('2d')!.drawImage(video, 0, 0, full.width, full.height);
  full.toBlob((b) => { if (b && handlers) handlers.frame(URL.createObjectURL(b)); }, 'image/jpeg', 0.85);
}

function stop() {
  clearInterval(timer);
  stream?.getTracks().forEach((t) => t.stop());
  const h = handlers;
  stream = video = last = handlers = null;
  h?.stop();
}

export const screenSource: ScreenSource = {
  supported: typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getDisplayMedia,
  reason: 'Этот браузер не умеет показывать экран. Сделайте скриншот задания и импортируйте его.',
  async start(on) {
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 5 }, audio: false });
    } catch (e) {
      if (e instanceof DOMException && e.name === 'NotAllowedError') return false;
      throw e;
    }
    handlers = on;
    stream.getVideoTracks()[0].addEventListener('ended', stop); // «Закрыть доступ» в самом браузере
    video = Object.assign(document.createElement('video'), { srcObject: stream, muted: true, playsInline: true });
    try {
      await video.play();
    } catch (e) {
      stop(); // не оставляем экран открытым, если показ не начался
      throw e;
    }
    if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission().catch(() => {});
    setTimeout(() => grab(true), 500);
    timer = setInterval(() => { grab(); handlers?.beat(); }, INTERVAL);
    return true;
  },
  stop,
  captureNow: () => grab(true),
  answer(a) { if (a) this.notify(a.title, a.body); },
  notify(title, body) {
    if (!document.hidden || !('Notification' in window) || Notification.permission !== 'granted') return;
    const n = new Notification(title, { body, tag: 'solver-task' });
    n.onclick = () => { window.focus(); n.close(); };
  },
  release: (uri) => URL.revokeObjectURL(uri),
};
