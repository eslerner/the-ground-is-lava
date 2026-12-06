import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.tsx';
import { lobbyStorageKey } from './multiplayer/lobbyStorage.ts';

vi.mock('peerjs', () => ({
  Peer: class {
    on() {
      return this;
    }
    destroy() {}
  },
}));

beforeEach(() => {
  window.matchMedia = vi.fn(() => ({ matches: false }) as MediaQueryList);
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  sessionStorage.clear();
});

function lobby() {
  return JSON.parse(sessionStorage.getItem(lobbyStorageKey()) ?? 'null');
}

function postFromGame(data: unknown) {
  act(() => {
    window.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(data) }));
  });
}

describe('App two-player wiring', () => {
  it('runs the lobby for the game, with no lobby controls on the page', () => {
    render(<App />);
    expect(lobby()).toMatchObject({ status: 'idle' });
    postFromGame({ type: 'PLAYER_MODE', players: 2 });
    expect(lobby()).toMatchObject({ role: 'host', status: 'connecting' });
    expect(screen.queryByRole('textbox')).toBeNull();
  });

  it('joins the code the game sends', () => {
    render(<App />);
    postFromGame({ type: 'JOIN', code: 'ABC234' });
    expect(lobby()).toMatchObject({ role: 'guest', code: 'ABC234' });
  });
});
