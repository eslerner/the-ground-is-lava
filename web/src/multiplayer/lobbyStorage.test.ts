import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { lobbyStorageKey, writeLobby } from './lobbyStorage.ts';
import { idleLobby } from './protocol.ts';

describe('writeLobby', () => {
  it('stores the snapshot as JSON under the key the game reads', () => {
    const stored = new Map<string, string>();
    const lobby = { ...idleLobby(), role: 'host' as const, code: 'ABC234' };
    writeLobby({ setItem: (key, value) => stored.set(key, value) }, lobby);
    assert.equal(lobbyStorageKey(), 'the_ground_is_lava_lobby');
    assert.deepEqual(JSON.parse(stored.get(lobbyStorageKey()) ?? ''), lobby);
  });
});
