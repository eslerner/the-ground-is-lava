import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { lobbyStorageKey } from './lobbyStorage.ts';
import type { LobbySnapshot } from './protocol.ts';
import type { LinkEvents, PeerNetwork } from './session.ts';
import { useMultiplayer, type MultiplayerOptions } from './useMultiplayer.ts';

// The real Peer is swapped for a recorder: no network in tests.
const peerIds = vi.hoisted(() => [] as (string | undefined)[]);
vi.mock('peerjs', () => ({
  Peer: class {
    constructor(id?: string) {
      peerIds.push(id);
    }
    on() {
      return this;
    }
    destroy() {}
  },
}));

function fakeNetwork() {
  const opened: { role: string; code: string; events: LinkEvents }[] = [];
  const link = (role: string) => (code: string, events: LinkEvents) => {
    opened.push({ role, code, events });
    return { send: vi.fn(), close: vi.fn() };
  };
  const network: PeerNetwork = { host: link('host'), join: link('guest') };
  return { opened, network };
}

function fakeStorage() {
  const items = new Map<string, string>();
  return {
    setItem: (key: string, value: string) => items.set(key, value),
    stored: (): LobbySnapshot => JSON.parse(items.get(lobbyStorageKey()) ?? 'null'),
  };
}

function setup(overrides: MultiplayerOptions = {}) {
  const storage = fakeStorage();
  const messages = new EventTarget();
  const clipboard = { writeText: vi.fn(() => Promise.resolve()) };
  const { opened, network } = fakeNetwork();
  const options: MultiplayerOptions = {
    storage,
    messages,
    network,
    clipboard,
    pageUrl: 'https://x.test/game/',
    random: () => 0,
    ...overrides,
  };
  const hook = renderHook(() => useMultiplayer(options));
  return { storage, messages, clipboard, opened, ...hook };
}

function postFromGame(target: EventTarget, data: unknown) {
  act(() => {
    target.dispatchEvent(new MessageEvent('message', { data }));
  });
}

afterEach(() => {
  peerIds.length = 0;
  sessionStorage.clear();
});

describe('useMultiplayer', () => {
  it('hands the game an idle lobby as the page opens', () => {
    const { storage } = setup();
    expect(storage.stored().status).toBe('idle');
  });

  it("follows the game's messages and shares the lobby with it", () => {
    const { storage, messages, opened } = setup();
    postFromGame(messages, JSON.stringify({ type: 'PLAYER_MODE', players: 2 }));
    expect(opened).toHaveLength(1);
    expect(storage.stored()).toMatchObject({ role: 'host', code: 'AAAAAA' });

    act(() => opened[0].events.onOpen());
    expect(storage.stored().status).toBe('waiting');
  });

  it('copies an invite link to this page when the game asks', async () => {
    const { storage, messages, clipboard } = setup();
    postFromGame(messages, { type: 'PLAYER_MODE', players: 2 });
    postFromGame(messages, { type: 'COPY_INVITE' });
    expect(clipboard.writeText).toHaveBeenCalledWith('https://x.test/game/?join=AAAAAA');
    await vi.waitFor(() => expect(storage.stored().invite).toBe('copied'));
  });

  it('joins the code typed into the game', () => {
    const { messages, opened } = setup();
    postFromGame(messages, { type: 'JOIN', code: 'ABC234' });
    expect(opened).toEqual([expect.objectContaining({ role: 'guest', code: 'ABC234' })]);
  });

  it('joins the game in an invite link', () => {
    const { opened, storage } = setup({ pageUrl: 'https://x.test/?join=abc234' });
    expect(opened).toEqual([expect.objectContaining({ role: 'guest', code: 'ABC234' })]);
    expect(storage.stored().role).toBe('guest');
  });

  it('stops listening and leaves the lobby when the page goes away', () => {
    const { storage, messages, opened, unmount } = setup();
    postFromGame(messages, { type: 'PLAYER_MODE', players: 2 });
    unmount();
    expect(storage.stored().status).toBe('idle');
    postFromGame(messages, { type: 'PLAYER_MODE', players: 2 });
    expect(opened).toHaveLength(1);
  });

  it('uses the real window, sessionStorage, clipboard and PeerJS by default', async () => {
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderHook(() => useMultiplayer());
    const stored = () => JSON.parse(sessionStorage.getItem(lobbyStorageKey()) ?? 'null');
    expect(stored()).toMatchObject({ status: 'idle' });

    postFromGame(window, { type: 'PLAYER_MODE', players: 2 });
    expect(peerIds).toHaveLength(1);
    expect(peerIds[0]).toMatch(/^the-ground-is-lava-[A-Z2-9]{6}$/);

    postFromGame(window, { type: 'COPY_INVITE' });
    const code = stored().code;
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/?join=${code}`);
  });

  it('joins through PeerJS with a random id', () => {
    window.history.replaceState(null, '', '/?join=ABC234');
    renderHook(() => useMultiplayer());
    window.history.replaceState(null, '', '/');
    expect(peerIds).toEqual([undefined]);
  });
});
