// The real PeerJS Peer, kept apart from peerNetwork.ts so that adapter loads
// (and is tested) without PeerJS itself.

import { Peer } from 'peerjs';
import type { PeerLike } from './peerNetwork.ts';

/** A Peer registered under id, or under a random id when none is given. */
export function createPeer(id?: string): PeerLike {
  return id === undefined ? new Peer() : new Peer(id);
}
