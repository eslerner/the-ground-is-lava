// Runs a MultiplayerSession for the page: hears the game's messages, hands
// the lobby to the game through sessionStorage, copies invite links when the
// game asks, and joins the game in an invite link. Everything it uses can be
// swapped out in tests. All the two-player screens are drawn by the game.

import { useEffect, useState } from 'react';
import { createPeer } from './createPeer.ts';
import { inviteLink, joinCodeFromUrl } from './joinCode.ts';
import { writeLobby, type LobbyStorage } from './lobbyStorage.ts';
import { peerJsNetwork } from './peerNetwork.ts';
import { MultiplayerSession, type PeerNetwork } from './session.ts';

export type MultiplayerOptions = {
  network?: PeerNetwork;
  storage?: LobbyStorage;
  random?: () => number;
  /** This page's address: invite links are built from it and read from it. */
  pageUrl?: string;
  /** Where the game's postMessage events arrive. */
  messages?: Pick<Window, 'addEventListener' | 'removeEventListener'>;
  clipboard?: Pick<Clipboard, 'writeText'>;
};

export function useMultiplayer(options: MultiplayerOptions = {}): void {
  // Built once; later option changes are ignored.
  const [setup] = useState(() => {
    const storage = options.storage ?? sessionStorage;
    const pageUrl = options.pageUrl ?? window.location.href;
    const clipboard = options.clipboard ?? navigator.clipboard;
    return {
      storage,
      pageUrl,
      messages: options.messages ?? window,
      session: new MultiplayerSession({
        network: options.network ?? peerJsNetwork(createPeer),
        random: options.random ?? Math.random,
        copyInvite: (code) => clipboard.writeText(inviteLink(pageUrl, code)),
        onChange: (lobby) => writeLobby(storage, lobby),
      }),
    };
  });

  useEffect(() => {
    const { session, storage, pageUrl, messages } = setup;
    // Replace whatever a previous visit left, so the game never sees it.
    writeLobby(storage, session.lobby);
    const onMessage = (event: MessageEvent) => session.handleGameMessage(event.data);
    messages.addEventListener('message', onMessage);
    const code = joinCodeFromUrl(pageUrl);
    if (code !== null) session.join(code);
    return () => {
      messages.removeEventListener('message', onMessage);
      session.leave();
    };
  }, [setup]);
}
