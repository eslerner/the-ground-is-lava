import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { peerIdFor } from './joinCode.ts';
import {
  errorMessage,
  peerJsNetwork,
  type ConnectionLike,
  type PeerFactory,
  type PeerLike,
} from './peerNetwork.ts';
import type { LinkEvents } from './session.ts';

type Listener = (value?: unknown) => void;

class FakeEmitter {
  private readonly listeners = new Map<string, Listener[]>();

  on(event: string, listener: Listener): this {
    this.listeners.set(event, [...(this.listeners.get(event) ?? []), listener]);
    return this;
  }

  emit(event: string, value?: unknown): void {
    for (const listener of this.listeners.get(event) ?? []) listener(value);
  }
}

class FakeConnection extends FakeEmitter implements ConnectionLike {
  sent: unknown[] = [];
  closed = false;

  send(data: unknown): void {
    this.sent.push(data);
  }

  close(): void {
    this.closed = true;
  }
}

class FakePeer extends FakeEmitter implements PeerLike {
  readonly id: string | undefined;
  destroyed = false;
  connected: { id: string; options: { reliable: boolean }; connection: FakeConnection }[] = [];

  constructor(id?: string) {
    super();
    this.id = id;
  }

  connect(id: string, options: { reliable: boolean }): FakeConnection {
    const connection = new FakeConnection();
    this.connected.push({ id, options, connection });
    return connection;
  }

  destroy(): void {
    this.destroyed = true;
  }
}

function recordingEvents() {
  const log: string[] = [];
  const events: LinkEvents = {
    onOpen: () => log.push('open'),
    onConnected: () => log.push('connected'),
    onMessage: (data) => log.push(`message:${JSON.stringify(data)}`),
    onDisconnected: () => log.push('disconnected'),
    onError: (message) => log.push(`error:${message}`),
  };
  return { log, events };
}

function setup() {
  const peers: FakePeer[] = [];
  const makePeer: PeerFactory = (id) => {
    const peer = new FakePeer(id);
    peers.push(peer);
    return peer;
  };
  return { peers, network: peerJsNetwork(makePeer), ...recordingEvents() };
}

describe('peerJsNetwork host', () => {
  it("registers under the code's peer id and reports opening", () => {
    const { peers, network, log, events } = setup();
    network.host('ABC234', events);
    assert.equal(peers[0].id, peerIdFor('ABC234'));
    peers[0].emit('open', peerIdFor('ABC234'));
    assert.deepEqual(log, ['open']);
  });

  it('talks to the guest that connects', () => {
    const { peers, network, log, events } = setup();
    const link = network.host('ABC234', events);
    link.send({ kind: 'finished', score: 1 }); // nobody to send to yet
    const guest = new FakeConnection();
    peers[0].emit('connection', guest);
    guest.emit('open');
    guest.emit('data', { kind: 'progress', score: 1, lives: 2 });
    link.send({ kind: 'finished', score: 3 });
    assert.deepEqual(log, ['connected', 'message:{"kind":"progress","score":1,"lives":2}']);
    assert.deepEqual(guest.sent, [{ kind: 'finished', score: 3 }]);
  });

  it('turns away a second guest, but accepts one after the first leaves', () => {
    const { peers, network, log, events } = setup();
    network.host('ABC234', events);
    const first = new FakeConnection();
    const second = new FakeConnection();
    peers[0].emit('connection', first);
    peers[0].emit('connection', second);
    second.emit('open');
    assert.equal(second.closed, true);
    assert.deepEqual(log, [], 'the turned-away guest is never reported');

    first.emit('close');
    assert.deepEqual(log, ['disconnected']);
    const third = new FakeConnection();
    peers[0].emit('connection', third);
    third.emit('open');
    assert.equal(third.closed, false);
    assert.deepEqual(log, ['disconnected', 'connected']);
  });

  it('reports peer and connection errors as sentences', () => {
    const { peers, network, log, events } = setup();
    network.host('ABC234', events);
    peers[0].emit('error', { type: 'unavailable-id' });
    const guest = new FakeConnection();
    peers[0].emit('connection', guest);
    guest.emit('error', { type: 'connection-closed' });
    assert.deepEqual(log, [
      'error:That join code is already taken. Try again.',
      'error:Lost the connection to the other player.',
    ]);
  });

  it('closing destroys the peer', () => {
    const { peers, network, events } = setup();
    network.host('ABC234', events).close();
    assert.equal(peers[0].destroyed, true);
  });
});

describe('peerJsNetwork join', () => {
  it('connects to the host once registered, reliably', () => {
    const { peers, network, log, events } = setup();
    const link = network.join('ABC234', events);
    assert.equal(peers[0].id, undefined, 'guests get a random id');
    link.send({ kind: 'finished', score: 1 }); // not connected yet
    peers[0].emit('open');
    const [{ id, options, connection }] = peers[0].connected;
    assert.equal(id, peerIdFor('ABC234'));
    assert.deepEqual(options, { reliable: true });

    connection.emit('open');
    link.send({ kind: 'start-request', difficulty: 'mid' });
    assert.deepEqual(connection.sent, [{ kind: 'start-request', difficulty: 'mid' }]);
    connection.emit('close');
    link.send({ kind: 'finished', score: 2 });
    assert.equal(connection.sent.length, 1, 'nothing is sent after the host left');
    assert.deepEqual(log, ['open', 'connected', 'disconnected']);
  });

  it('reports a code nobody is hosting', () => {
    const { peers, network, log, events } = setup();
    network.join('ABC234', events);
    peers[0].emit('error', { type: 'peer-unavailable' });
    assert.deepEqual(log, ['error:No game found with that join code.']);
  });

  it('closing destroys the peer', () => {
    const { peers, network, events } = setup();
    network.join('ABC234', events).close();
    assert.equal(peers[0].destroyed, true);
  });
});

describe('errorMessage', () => {
  it('explains each kind of PeerJS error', () => {
    const cases: [unknown, string][] = [
      [{ type: 'peer-unavailable' }, 'No game found with that join code.'],
      [{ type: 'unavailable-id' }, 'That join code is already taken. Try again.'],
      [{ type: 'browser-incompatible' }, "This browser can't play two-player games."],
      [{ type: 'network' }, "Can't reach the two-player server. Check your connection."],
      [{ type: 'server-error' }, "Can't reach the two-player server. Check your connection."],
      [{ type: 'socket-error' }, "Can't reach the two-player server. Check your connection."],
      [{ type: 'socket-closed' }, "Can't reach the two-player server. Check your connection."],
      [{ type: 'other' }, 'Lost the connection to the other player.'],
      [null, 'Lost the connection to the other player.'],
      ['text', 'Lost the connection to the other player.'],
    ];
    for (const [error, expected] of cases) {
      assert.equal(errorMessage(error), expected, JSON.stringify(error));
    }
  });
});
