// The page hands the lobby to the game through sessionStorage, which the game
// (served from this same site) reads every frame.

import type { LobbySnapshot } from './protocol.ts';

/** Must match PageStorageKey.LOBBY in the game's config/data_structs.py. */
export function lobbyStorageKey(): string {
  return 'the_ground_is_lava_lobby';
}

/** The part of sessionStorage this module uses. */
export interface LobbyStorage {
  setItem(key: string, value: string): void;
}

export function writeLobby(storage: LobbyStorage, lobby: LobbySnapshot): void {
  storage.setItem(lobbyStorageKey(), JSON.stringify(lobby));
}
