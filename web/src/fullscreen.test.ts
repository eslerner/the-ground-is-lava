import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  canStartFullscreen,
  enterFullscreen,
  fullscreenOnTap,
  isPhone,
  leaveFullscreen,
  type TapEvent,
  type TapSource,
} from './fullscreen.ts';

/** A fullscreen-capable element plus its document's fullscreen state. */
function fakeScreen({ enabled = true, refuse = false } = {}) {
  const calls: string[] = [];
  const state = { fullscreenEnabled: enabled, fullscreenElement: null as unknown };
  const target = {
    requestFullscreen: async () => {
      calls.push('fullscreen');
      if (refuse) throw new Error('refused');
      state.fullscreenElement = target;
    },
  };
  return { calls, state, target };
}

/** A window that records listeners and lets the test fire taps at them. */
function fakeWindow() {
  const listeners = new Map<string, Set<(event: TapEvent) => void>>();
  const source: TapSource = {
    addEventListener: (type, listener, options) => {
      assert.equal(options.capture, true, 'Listens before the game handles the tap');
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type)?.add(listener);
    },
    removeEventListener: (type, listener) => {
      listeners.get(type)?.delete(listener);
    },
  };
  const fire = (event: TapEvent) => {
    for (const listener of listeners.get(event.type) ?? []) listener(event);
  };
  const count = () => [...listeners.values()].reduce((n, set) => n + set.size, 0);
  return { source, fire, count };
}

/** Let pending promise callbacks run. */
function settle(): Promise<unknown> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

describe('isPhone', () => {
  it('is true when the main pointer is a finger', () => {
    const queries: string[] = [];
    const matchMedia = (query: string) => {
      queries.push(query);
      return { matches: true };
    };
    assert.equal(isPhone(matchMedia), true);
    assert.deepEqual(queries, ['(pointer: coarse)']);
  });

  it('is false with a mouse', () => {
    assert.equal(isPhone(() => ({ matches: false })), false);
  });
});

describe('canStartFullscreen', () => {
  it('accepts a finger or pen lifting', () => {
    assert.equal(canStartFullscreen({ type: 'touchend' }), true);
    assert.equal(canStartFullscreen({ type: 'pointerup', pointerType: 'touch' }), true);
    assert.equal(canStartFullscreen({ type: 'pointerup', pointerType: 'pen' }), true);
  });

  it('ignores the mouse and events browsers do not trust for fullscreen', () => {
    assert.equal(canStartFullscreen({ type: 'pointerup', pointerType: 'mouse' }), false);
    assert.equal(canStartFullscreen({ type: 'pointerdown', pointerType: 'touch' }), false);
    assert.equal(canStartFullscreen({ type: 'touchstart' }), false);
    assert.equal(canStartFullscreen({ type: 'scroll' }), false);
  });
});

describe('enterFullscreen', () => {
  it('goes fullscreen, then locks to landscape', async () => {
    const { calls, state, target } = fakeScreen();
    const orientation = {
      lock: async (o: 'landscape') => {
        calls.push(`lock ${o}`);
      },
    };
    assert.equal(await enterFullscreen(target, state, orientation), true);
    assert.deepEqual(calls, ['fullscreen', 'lock landscape']);
  });

  it('works where orientation cannot be locked', async () => {
    const { state, target } = fakeScreen();
    assert.equal(await enterFullscreen(target, state, {}), true);
    assert.equal(await enterFullscreen(fakeScreen().target, fakeScreen().state), true);
  });

  it('still counts as fullscreen if the orientation lock is refused', async () => {
    const { state, target } = fakeScreen();
    const orientation = {
      lock: async () => {
        throw new Error('not supported');
      },
    };
    assert.equal(await enterFullscreen(target, state, orientation), true);
  });

  it('does nothing when already fullscreen', async () => {
    const { calls, state, target } = fakeScreen();
    state.fullscreenElement = target;
    assert.equal(await enterFullscreen(target, state), false);
    assert.deepEqual(calls, []);
  });

  it('does nothing where fullscreen is unsupported (iPhone Safari)', async () => {
    const { calls, state, target } = fakeScreen({ enabled: false });
    assert.equal(await enterFullscreen(target, state), false);
    assert.deepEqual(calls, []);
  });

  it('reports a refused request instead of throwing', async () => {
    const { state, target } = fakeScreen({ refuse: true });
    assert.equal(await enterFullscreen(target, state), false);
  });
});

describe('fullscreenOnTap', () => {
  it('enters fullscreen on the first tap, with no button to press', async () => {
    const window = fakeWindow();
    let entered = 0;
    fullscreenOnTap(window.source, async () => {
      entered += 1;
    });

    window.fire({ type: 'pointerup', pointerType: 'touch' });
    await settle();
    assert.equal(entered, 1);
  });

  it('counts one tap once, though it fires both pointerup and touchend', async () => {
    const window = fakeWindow();
    let entered = 0;
    let finish = () => {};
    fullscreenOnTap(window.source, () => {
      entered += 1;
      return new Promise<void>((resolve) => {
        finish = resolve;
      });
    });

    window.fire({ type: 'pointerup', pointerType: 'touch' });
    window.fire({ type: 'touchend' });
    assert.equal(entered, 1, 'Second event ignored while the first is pending');

    finish();
    await settle();
    window.fire({ type: 'touchend' });
    assert.equal(entered, 2, 'A later tap can re-enter after leaving fullscreen');
  });

  it('ignores mouse clicks', async () => {
    const window = fakeWindow();
    let entered = 0;
    fullscreenOnTap(window.source, async () => {
      entered += 1;
    });
    window.fire({ type: 'pointerup', pointerType: 'mouse' });
    await settle();
    assert.equal(entered, 0);
  });

  it('keeps listening after a failed attempt', async () => {
    const window = fakeWindow();
    let attempts = 0;
    fullscreenOnTap(window.source, async () => {
      attempts += 1;
      throw new Error('refused');
    });
    window.fire({ type: 'touchend' });
    await settle();
    window.fire({ type: 'touchend' });
    await settle();
    assert.equal(attempts, 2);
  });

  it('stops listening when cleaned up', async () => {
    const window = fakeWindow();
    let entered = 0;
    const stop = fullscreenOnTap(window.source, async () => {
      entered += 1;
    });
    assert.equal(window.count(), 2);
    stop();
    assert.equal(window.count(), 0);
    window.fire({ type: 'touchend' });
    await settle();
    assert.equal(entered, 0);
  });

  it('wires up with enterFullscreen end to end', async () => {
    const window = fakeWindow();
    const { calls, state, target } = fakeScreen();
    fullscreenOnTap(window.source, () => enterFullscreen(target, state));

    window.fire({ type: 'touchend' });
    await settle();
    window.fire({ type: 'touchend' });
    await settle();
    assert.deepEqual(calls, ['fullscreen'], 'Second tap: already fullscreen');
  });
});

describe('leaveFullscreen', () => {
  it('leaves fullscreen when it is on', async () => {
    let exited = 0;
    const state = {
      fullscreenElement: {},
      exitFullscreen: async () => {
        exited += 1;
      },
    };
    assert.equal(await leaveFullscreen(state), true);
    assert.equal(exited, 1);
  });

  it('does nothing when not fullscreen', async () => {
    let exited = 0;
    const state = {
      fullscreenElement: null,
      exitFullscreen: async () => {
        exited += 1;
      },
    };
    assert.equal(await leaveFullscreen(state), false);
    assert.equal(exited, 0);
  });

  it('copes with browsers without exitFullscreen, or that refuse', async () => {
    assert.equal(await leaveFullscreen({ fullscreenElement: {} }), false);
    const refusing = {
      fullscreenElement: {},
      exitFullscreen: async () => {
        throw new Error('refused');
      },
    };
    assert.equal(await leaveFullscreen(refusing), false);
  });
});
