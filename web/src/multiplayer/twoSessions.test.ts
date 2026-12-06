// Two real sessions, host and guest, wired straight to each other: the whole
// lobby as both players see it, with no network in between.

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { MultiplayerSession, type LinkEvents, type PeerNetwork } from './session.ts';

/** A network where the guest's join reaches the host's lobby at once. */
function pairedNetwork(): PeerNetwork & { connect: () => void } {
  const hosts = new Map<string, LinkEvents>();
  let pending: (() => void) | null = null;
  const copy = (message: unknown) => JSON.parse(JSON.stringify(message));
  let toGuest: (message: unknown) => void = () => {};
  return {
    host(code, events) {
      hosts.set(code, events);
      events.onOpen();
      return { send: (message) => toGuest(message), close() {} };
    },
    join(code, events) {
      const host = hosts.get(code);
      assert.ok(host, 'the guest joins a hosted code');
      toGuest = (message) => events.onMessage(copy(message));
      pending = () => {
        host.onConnected();
        events.onConnected();
      };
      return { send: (message) => host.onMessage(copy(message)), close() {} };
    },
    connect: () => pending?.(),
  };
}

function player(network: PeerNetwork): MultiplayerSession {
  return new MultiplayerSession({
    network,
    random: Math.random,
    copyInvite: () => Promise.resolve(),
    onChange: () => {},
  });
}

const ready = (session: MultiplayerSession, difficulty = 'mid') =>
  session.handleGameMessage({ type: 'READY', ready: true, difficulty });

const dies = (session: MultiplayerSession, score: number) =>
  session.handleGameMessage({ type: 'GAME_OVER', score, difficulty: 'mid' });

function lobbyOfTwo() {
  const network = pairedNetwork();
  const host = player(network);
  const guest = player(network);
  host.handleGameMessage({ type: 'PLAYER_MODE', players: 2 });
  const code = host.lobby.code;
  assert.ok(code);
  guest.join(code);
  network.connect();
  return { host, guest };
}

describe('two players in one lobby', () => {
  it('race only once both have readied up, at the host difficulty', () => {
    const { host, guest } = lobbyOfTwo();
    ready(guest, 'easy');
    assert.equal(host.lobby.status, 'rival-ready');
    assert.equal(guest.lobby.status, 'you-ready');
    ready(host, 'hard');
    assert.equal(host.lobby.status, 'racing');
    assert.equal(guest.lobby.status, 'racing');
    assert.deepEqual(guest.lobby.start, host.lobby.start);
    assert.equal(host.lobby.start?.difficulty, 'hard');
  });

  it('ready up again after both players die, whoever goes first', () => {
    const { host, guest } = lobbyOfTwo();
    const starts: string[] = [];
    for (const first of [guest, host, guest]) {
      const second = first === host ? guest : host;
      ready(first);
      ready(second);
      const race = host.lobby.start;
      assert.ok(race);
      assert.equal(guest.lobby.start?.id, race.id, 'both run the same race');
      starts.push(race.id);
      dies(guest, 3);
      dies(host, 5);
      assert.equal(host.lobby.outcome, 'won');
      assert.equal(guest.lobby.outcome, 'lost');
      assert.equal(host.lobby.status, 'ready');
      assert.equal(guest.lobby.status, 'ready');
    }
    assert.equal(new Set(starts).size, 3, 'every race is a new one');
  });
});
