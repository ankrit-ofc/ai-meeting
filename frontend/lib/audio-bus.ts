// Tiny event bus so chat citations can seek the audio player without prop drilling.

export type AudioSeekDetail = { seconds: number };

export const AUDIO_SEEK_EVENT = "echo:audio-seek";

export function emitAudioSeek(seconds: number) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent<AudioSeekDetail>(AUDIO_SEEK_EVENT, { detail: { seconds } }));
}

export function onAudioSeek(handler: (seconds: number) => void): () => void {
  if (typeof window === "undefined") return () => {};
  const fn = (e: Event) => handler((e as CustomEvent<AudioSeekDetail>).detail.seconds);
  window.addEventListener(AUDIO_SEEK_EVENT, fn);
  return () => window.removeEventListener(AUDIO_SEEK_EVENT, fn);
}
