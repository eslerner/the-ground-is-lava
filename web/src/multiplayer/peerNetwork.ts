// PeerNetwork over PeerJS: browsers connect directly (WebRTC); the free
// public PeerJS server only introduces them. Peer construction is injected
// (see createPeer.ts), so this adapter is tested without a network.

import { peerIdFor } from './joinCode.ts';
import type { LinkEvents, PeerLink, PeerNetwork } from './session.ts';

type Listener = (value?: unknown) => void;

/** The parts of a PeerJS DataConnection used here. */
export interface ConnectionLike {
  on(event: 'open' | 'data' | 'close' | 'error', listener: Listener): unknown;
  send(data: unknown): void;
  close(): void;
}

/** The parts of a PeerJS Peer used here. */
export interface PeerLike {
  on(event: 'open' | 'connection' | 'error', listener: Listener): unknown;
  connect(id: string, options: { reliable: boolean }): ConnectionLike;
  destroy(): void;
}

/** Makes a Peer: registered under id, or under a random id when none given. */
export type PeerFactory = (id?: string) => PeerLike;

/** A sentence for a PeerJS error, for the page and the game's lobby line. */
export function errorMessage(error: unknown): string {
  const type = (error as { type?: unknown } | null)?.type;
  switch (type) {
    case 'peer-unavailable':
      return 'No game found with that join code.';
    case 'unavailable-id':
      return 'That join code is already taken. Try again.';
    case 'browser-incompatible':
      return "This browser can't play two-player games.";
    case 'network':
    case 'server-error':
    case 'socket-error':
    case 'socket-closed':
      return "Can't reach the two-player server. Check your connection.";
    default:
      return 'Lost the connection to the other player.';
  }
}

function wire(connection: ConnectionLike, events: LinkEvents, onGone: () => void): void {
  connection.on('open', () => events.onConnected());
  connection.on('data', (data) => events.onMessage(data));
  connection.on('close', () => {
    onGone();
    events.onDisconnected();
  });
  connection.on('error', (error) => events.onError(errorMessage(error)));
}

export function peerJsNetwork(makePeer: PeerFactory): PeerNetwork {
  return {
    host(code, events): PeerLink {
      const peer = makePeer(peerIdFor(code));
      let guest: ConnectionLike | null = null;
      peer.on('open', () => events.onOpen());
      peer.on('connection', (value) => {
        const connection = value as ConnectionLike;
        if (guest) {
          // One guest per lobby: turn away anyone else.
          connection.on('open', () => connection.close());
          return;
        }
        guest = connection;
        wire(connection, events, () => {
          guest = null;
        });
      });
      peer.on('error', (error) => events.onError(errorMessage(error)));
      return { send: (message) => guest?.send(message), close: () => peer.destroy() };
    },

    join(code, events): PeerLink {
      const peer = makePeer();
      let host: ConnectionLike | null = null;
      peer.on('open', () => {
        events.onOpen();
        host = peer.connect(peerIdFor(code), { reliable: true });
        wire(host, events, () => {
          host = null;
        });
      });
      peer.on('error', (error) => events.onError(errorMessage(error)));
      return { send: (message) => host?.send(message), close: () => peer.destroy() };
    },
  };
}
