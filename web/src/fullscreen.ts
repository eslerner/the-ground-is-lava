// Phones play fullscreen by default. Browsers only allow fullscreen in response
// to a tap, so the game page goes fullscreen on the player's first tap inside
// it (pygbag's "touch to start", or picking a difficulty) and again on any later
// tap if they have left fullscreen. Written against small interfaces rather
// than the DOM so it can be tested without a browser.

/** Something that can go fullscreen, e.g. the game page's <html> element. */
export interface FullscreenTarget {
  requestFullscreen(): Promise<void>;
}

/** The fullscreen state of the document that owns the target. */
export interface FullscreenState {
  readonly fullscreenEnabled: boolean;
  readonly fullscreenElement: unknown;
}

/** screen.orientation, where the browser supports locking it (Android). */
export interface OrientationLock {
  lock?: (orientation: 'landscape') => Promise<void>;
}

/** The parts of a tap event that decide whether it may start fullscreen. */
export type TapEvent = { readonly type: string; readonly pointerType?: string };

type TapListener = (event: TapEvent) => void;

/** Where taps are heard: the game page's window. */
export interface TapSource {
  addEventListener(type: string, listener: TapListener, options: { capture: boolean }): void;
  removeEventListener(type: string, listener: TapListener, options: { capture: boolean }): void;
}

/** True for a phone or tablet, whose main pointer is a finger. */
export function isPhone(matchMedia: (query: string) => { matches: boolean }): boolean {
  return matchMedia('(pointer: coarse)').matches;
}

/**
 * True for the events a browser accepts as permission to go fullscreen: a
 * finger or pen lifting (pointerup / touchend). Mouse buttons are left alone,
 * so desktop play never jumps to fullscreen.
 */
export function canStartFullscreen(event: TapEvent): boolean {
  if (event.type === 'touchend') return true;
  return event.type === 'pointerup' && event.pointerType !== 'mouse';
}

/**
 * Put the target fullscreen and, where supported, lock to landscape.
 * Resolves true if fullscreen was entered; false if it wasn't possible or
 * already on. Never throws: a refusal leaves the normal layout in place.
 */
export async function enterFullscreen(
  target: FullscreenTarget,
  state: FullscreenState,
  orientation?: OrientationLock,
): Promise<boolean> {
  if (!state.fullscreenEnabled || state.fullscreenElement) return false;
  try {
    await target.requestFullscreen();
  } catch {
    return false;
  }
  try {
    await orientation?.lock?.('landscape');
  } catch {
    // Orientation lock is optional (not supported on every phone).
  }
  return true;
}

/**
 * Call enter() on each tap that may start fullscreen. While one request is
 * still settling, more taps (a single tap fires both pointerup and touchend)
 * are ignored. Returns a function that stops listening.
 */
export function fullscreenOnTap(source: TapSource, enter: () => Promise<unknown>): () => void {
  const eventTypes = ['pointerup', 'touchend'];
  const options = { capture: true };
  let pending = false;

  const listener: TapListener = (event) => {
    if (pending || !canStartFullscreen(event)) return;
    pending = true;
    enter()
      .catch(() => undefined)
      .finally(() => {
        pending = false;
      });
  };

  for (const type of eventTypes) source.addEventListener(type, listener, options);
  return () => {
    for (const type of eventTypes) source.removeEventListener(type, listener, options);
  };
}

/** A document that can leave fullscreen. */
export interface ExitableFullscreen {
  readonly fullscreenElement: unknown;
  exitFullscreen?: () => Promise<void>;
}

/**
 * Leave fullscreen if it is on, e.g. so the page can show the name box after
 * a new high score. Resolves true if it left. Never throws.
 */
export async function leaveFullscreen(state: ExitableFullscreen): Promise<boolean> {
  if (!state.fullscreenElement || !state.exitFullscreen) return false;
  try {
    await state.exitFullscreen();
    return true;
  } catch {
    return false;
  }
}
