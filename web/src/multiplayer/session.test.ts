import assert from 'node:assert/strict';
import { beforeEach, describe, it } from 'node:test';

import type { LobbySnapshot, PeerMessage } from './protocol.ts';
import { MultiplayerSession, type LinkEvents, type PeerLink } from './session.ts';

type FakeLink = PeerLink & {
  role: 'host' | 'guest';
  code: string;
  events: LinkEvents;
  sent: PeerMessage[];
  closed: boolean;
};

function fakeNetwork() {
  const links: FakeLink[] = [];
  const open = (role: FakeLink['role']) => (code: string, events: LinkEvents) => {
    const link: FakeLink = {
      role,
      code,
      events,
      sent: [],
      closed: false,
      send(message) {
        link.sent.push(message);
      },
      close() {
        link.closed = true;
      },
    };
    links.push(link);
    return link;
  };
  return { links, host: open('host'), join: open('guest') };
}

let network: ReturnType<typeof fakeNetwork>;
let changes: LobbySnapshot[];
let session: MultiplayerSession;
let copied: string[];
let copyWorks: boolean;

/** The current lobby (a call, so assertions don't narrow its type for later reads). */
function lobby(): LobbySnapshot {
  return session.lobby;
}

function lastLink(): FakeLink {
  const link = network.links.at(-1);
  assert.ok(link, 'a link was opened');
  return link;
}

const game = {
  mode: (players: number) => session.handleGameMessage({ type: 'PLAYER_MODE', players }),
  ready: (ready = true, difficulty = 'hard') =>
    session.handleGameMessage({ type: 'READY', ready, difficulty }),
  progress: (score: number, lives: number) =>
    session.handleGameMessage({ type: 'PROGRESS', score, lives }),
  over: (score: number) =>
    session.handleGameMessage({ type: 'GAME_OVER', score, difficulty: 'hard' }),
};

/** Host a lobby and have a guest connect to it. */
function hostWithGuest(): FakeLink {
  game.mode(2);
  const link = lastLink();
  link.events.onOpen();
  link.events.onConnected();
  return link;
}

/** The other player readies up (or stops being ready). */
function rivalReady(link: FakeLink, ready = true): void {
  link.events.onMessage({ kind: 'ready', ready });
}

/** Both players ready up: this one first, at this difficulty. */
function bothReady(link: FakeLink, difficulty = 'hard'): void {
  game.ready(true, difficulty);
  rivalReady(link);
}

/** Host, let a guest in and start a race. */
function hostRacing(): FakeLink {
  const link = hostWithGuest();
  bothReady(link);
  link.sent.length = 0;
  return link;
}

beforeEach(() => {
  network = fakeNetwork();
  changes = [];
  copied = [];
  copyWorks = true;
  session = new MultiplayerSession({
    network,
    random: () => 0.5,
    copyInvite: (code) => {
      copied.push(code);
      return copyWorks ? Promise.resolve() : Promise.reject(new Error('denied'));
    },
    onChange: (lobby) => changes.push(lobby),
  });
});

describe('MultiplayerSession hosting', () => {
  it('starts idle, with no connection', () => {
    assert.equal(session.lobby.status, 'idle');
    assert.equal(network.links.length, 0);
  });

  it('makes a lobby with a join code when the game picks 2 players', () => {
    game.mode(2);
    const link = lastLink();
    assert.equal(link.role, 'host');
    assert.match(link.code, /^[A-Z2-9]{6}$/);
    assert.equal(session.lobby.role, 'host');
    assert.equal(session.lobby.code, link.code);
    assert.equal(session.lobby.status, 'connecting');

    link.events.onOpen();
    assert.equal(session.lobby.status, 'waiting');
    assert.deepEqual(changes.at(-1), session.lobby, 'every change is reported');
  });

  it('keeps the same lobby if 2 players is picked again', () => {
    game.mode(2);
    game.mode(2);
    assert.equal(network.links.length, 1);
  });

  it('is ready once a guest connects', () => {
    hostWithGuest();
    assert.equal(session.lobby.status, 'ready');
  });

  it('ignores READY UP while waiting for a guest', () => {
    game.mode(2);
    lastLink().events.onOpen();
    game.ready();
    assert.equal(session.lobby.start, null);
    assert.equal(session.lobby.meReady, false);
    assert.deepEqual(lastLink().sent, []);
  });

  it('tells the guest when the host readies up, and waits for them', () => {
    const link = hostWithGuest();
    game.ready(true, 'easy');
    assert.deepEqual(link.sent, [{ kind: 'ready', ready: true }]);
    assert.equal(session.lobby.status, 'you-ready');
    assert.equal(session.lobby.start, null);
  });

  it('shows the guest is ready, and waits for the host', () => {
    const link = hostWithGuest();
    rivalReady(link);
    assert.equal(session.lobby.status, 'rival-ready');
    assert.equal(session.lobby.start, null);
  });

  it('lets either player take back their ready', () => {
    const link = hostWithGuest();
    game.ready(true);
    game.ready(false);
    assert.equal(session.lobby.status, 'ready');
    rivalReady(link);
    rivalReady(link, false);
    game.ready(true);
    assert.equal(session.lobby.status, 'you-ready', 'no race: the guest backed out');
    assert.equal(session.lobby.start, null);
  });

  it("starts a race at the host's difficulty once both are ready", () => {
    const link = hostWithGuest();
    rivalReady(link);
    link.sent.length = 0;
    game.ready(true, 'easy');
    const race = session.lobby.start;
    assert.ok(race);
    assert.equal(race.difficulty, 'easy');
    assert.deepEqual(link.sent, [
      { kind: 'ready', ready: true },
      { kind: 'start', race },
    ]);
    assert.equal(session.lobby.status, 'racing');
    assert.equal(session.lobby.meReady, false, 'ready is used up by the race');
    assert.equal(session.lobby.rivalReady, false);
    assert.deepEqual(session.lobby.rival, {
      score: 0,
      lives: 0,
      finished: false,
      connected: true,
      pose: null,
    });
  });

  it('starts when the guest readies up last, and ignores starts from the guest', () => {
    const link = hostWithGuest();
    link.events.onMessage({ kind: 'start', race: { id: 'x', seed: 1, difficulty: 'mid' } });
    assert.equal(session.lobby.start, null);
    game.ready(true, 'mid');
    rivalReady(link);
    assert.equal(lobby().start?.difficulty, 'mid');
  });

  it('ignores ready-ups while a race is on', () => {
    const link = hostRacing();
    const race = session.lobby.start;
    game.ready();
    rivalReady(link);
    assert.equal(lobby().start, race);
    assert.deepEqual(link.sent, []);
  });

  it('both players can ready up again after a race, guest first or host first', () => {
    const link = hostRacing();
    const first = session.lobby.start;
    game.over(4);
    link.events.onMessage({ kind: 'finished', score: 6 });
    assert.equal(session.lobby.status, 'ready');
    rivalReady(link);
    assert.equal(session.lobby.status, 'rival-ready');
    game.ready(true, 'mid');
    const second = session.lobby.start;
    assert.ok(second);
    assert.notEqual(second, first);
    assert.equal(session.lobby.status, 'racing');
    assert.equal(session.lobby.outcome, null);
  });

  it('goes back to waiting when the guest leaves, forgetting who was ready', () => {
    const link = hostWithGuest();
    game.ready();
    rivalReady(link, true);
    link.events.onDisconnected();
    assert.equal(session.lobby.status, 'waiting');
    assert.equal(session.lobby.meReady, false);
    assert.equal(session.lobby.rivalReady, false);
    assert.equal(link.closed, false, 'the lobby stays open for someone else');
  });

  it('starts fresh when a new guest arrives', () => {
    const link = hostRacing();
    link.events.onDisconnected();
    link.events.onConnected();
    assert.equal(session.lobby.status, 'ready');
    assert.equal(session.lobby.start, null);
    assert.equal(session.lobby.rival, null);
  });
});

describe('MultiplayerSession joining', () => {
  it('rejects a code that cannot be valid', () => {
    assert.equal(session.join('nope'), false);
    assert.equal(network.links.length, 0);
  });

  it('joins the host of a code', () => {
    assert.equal(session.join('abc 234'), true);
    const link = lastLink();
    assert.equal(link.role, 'guest');
    assert.equal(link.code, 'ABC234');
    link.events.onOpen();
    assert.equal(session.lobby.status, 'connecting', 'opening alone is not joining');
    link.events.onConnected();
    assert.equal(session.lobby.role, 'guest');
    assert.equal(session.lobby.status, 'ready');
  });

  it('readies up with the host, and starts when the host says so', () => {
    session.join('ABC234');
    const link = lastLink();
    link.events.onConnected();
    game.ready(true, 'easy');
    assert.deepEqual(link.sent, [{ kind: 'ready', ready: true }]);
    assert.equal(session.lobby.status, 'you-ready');

    rivalReady(link);
    assert.equal(session.lobby.start, null, 'only the host starts races');
    assert.equal(session.lobby.status, 'you-ready');
    const race = { id: 'r1', seed: 3, difficulty: 'easy' };
    link.events.onMessage({ kind: 'start', race });
    assert.deepEqual(session.lobby.start, race);
    assert.equal(session.lobby.status, 'racing');
  });

  it('reports the host leaving as an error', () => {
    session.join('ABC234');
    const link = lastLink();
    link.events.onConnected();
    link.events.onDisconnected();
    assert.equal(link.closed, true);
    assert.equal(session.lobby.role, 'none');
    assert.equal(session.lobby.status, 'error');
    assert.equal(session.lobby.error, 'The other player left.');
  });

  it('closes a hosted lobby before joining another', () => {
    game.mode(2);
    const hosting = lastLink();
    session.join('ABC234');
    assert.equal(hosting.closed, true);
    assert.equal(session.lobby.role, 'guest');
  });
});

describe('MultiplayerSession races', () => {
  it('relays progress only while this player is racing', () => {
    game.progress(1, 3);
    const link = hostRacing();
    game.progress(2, 3);
    game.over(2);
    game.progress(3, 3);
    assert.deepEqual(link.sent, [
      { kind: 'progress', score: 2, lives: 3 },
      { kind: 'finished', score: 2 },
    ]);
  });

  it("tracks the rival's progress", () => {
    const link = hostRacing();
    link.events.onMessage({ kind: 'progress', score: 4, lives: 2 });
    assert.deepEqual(session.lobby.rival, {
      score: 4,
      lives: 2,
      finished: false,
      connected: true,
      pose: null,
    });
  });

  it('ignores rival progress outside a race or after they finished', () => {
    const link = hostWithGuest();
    link.events.onMessage({ kind: 'progress', score: 4, lives: 2 });
    assert.equal(session.lobby.rival, null);
    bothReady(link);
    link.events.onMessage({ kind: 'finished', score: 6 });
    link.events.onMessage({ kind: 'progress', score: 9, lives: 1 });
    assert.equal(lobby().rival?.score, 6);
  });

  it('waits for the rival, then decides the race', () => {
    const link = hostRacing();
    game.over(10);
    assert.equal(session.lobby.myScore, 10);
    assert.equal(session.lobby.outcome, null);
    assert.equal(session.lobby.status, 'racing');
    link.events.onMessage({ kind: 'finished', score: 7 });
    assert.equal(session.lobby.outcome, 'won');
    assert.equal(session.lobby.status, 'ready', 'a new race can start');
  });

  it('decides the race when the rival finishes first', () => {
    const link = hostRacing();
    link.events.onMessage({ kind: 'finished', score: 7 });
    assert.equal(session.lobby.status, 'racing');
    game.over(5);
    assert.equal(session.lobby.outcome, 'lost');
  });

  it('counts a finish from a rival it never heard from', () => {
    const link = hostWithGuest();
    link.events.onMessage({ kind: 'finished', score: 3 });
    assert.deepEqual(session.lobby.rival, {
      score: 3,
      lives: 0,
      finished: true,
      connected: true,
      pose: null,
    });
  });

  it('only counts the first GAME_OVER of a race', () => {
    const link = hostRacing();
    game.over(5);
    game.over(8);
    assert.equal(session.lobby.myScore, 5);
    assert.equal(link.sent.length, 1);
  });

  it('ignores GAME_OVER outside a race', () => {
    hostWithGuest();
    game.over(5);
    assert.equal(session.lobby.myScore, null);
  });

  it('gives the win to the player left when the rival leaves mid-race', () => {
    const link = hostRacing();
    link.events.onDisconnected();
    assert.equal(session.lobby.rival?.connected, false);
    game.over(1);
    assert.equal(session.lobby.outcome, 'won');
  });
});

describe('MultiplayerSession errors and leaving', () => {
  it('shows connection errors and closes the link', () => {
    game.mode(2);
    const link = lastLink();
    link.events.onError('No game found with that join code.');
    assert.equal(link.closed, true);
    assert.equal(session.lobby.status, 'error');
    assert.equal(session.lobby.role, 'none');
    assert.equal(session.lobby.error, 'No game found with that join code.');
  });

  it('can host again after an error', () => {
    game.mode(2);
    lastLink().events.onError('oops');
    game.mode(2);
    assert.equal(network.links.length, 2);
    assert.equal(session.lobby.status, 'connecting');
    assert.equal(session.lobby.error, null);
  });

  it('leaves the lobby when the game goes back to 1 player', () => {
    const link = hostWithGuest();
    game.mode(1);
    assert.equal(link.closed, true);
    assert.equal(session.lobby.status, 'idle');
    assert.equal(session.lobby.role, 'none');
  });

  it('ignores events from a connection it already closed', () => {
    const link = hostWithGuest();
    session.leave();
    const before = changes.length;
    link.events.onConnected();
    link.events.onMessage({ kind: 'finished', score: 1 });
    link.events.onDisconnected();
    link.events.onError('late');
    assert.equal(changes.length, before);
    assert.equal(session.lobby.status, 'idle');
  });

  it('ignores messages that are not for it', () => {
    const link = hostWithGuest();
    session.handleGameMessage('junk');
    link.events.onMessage('junk');
    assert.equal(session.lobby.status, 'ready');
  });

  it('can leave when it never joined anything', () => {
    session.leave();
    assert.equal(session.lobby.status, 'idle');
  });
});

const POSE = { x: 300, z: 0, crouching: false, facing_right: true, frame: 1, visible: true };

describe('MultiplayerSession runners', () => {
  it("relays this player's pose only while racing", () => {
    session.handleGameMessage({ type: 'POSE', pose: POSE });
    const link = hostRacing();
    session.handleGameMessage({ type: 'POSE', pose: POSE });
    game.over(1);
    session.handleGameMessage({ type: 'POSE', pose: { ...POSE, x: 5 } });
    assert.deepEqual(link.sent, [
      { kind: 'pose', pose: POSE },
      { kind: 'finished', score: 1 },
    ]);
  });

  it("keeps the rival's latest pose for the game's ghost", () => {
    const link = hostRacing();
    link.events.onMessage({ kind: 'pose', pose: POSE });
    assert.deepEqual(lobby().rival?.pose, POSE);
  });

  it('ignores rival poses outside a race or after they finished', () => {
    const link = hostWithGuest();
    link.events.onMessage({ kind: 'pose', pose: POSE });
    assert.equal(lobby().rival, null);
    bothReady(link);
    link.events.onMessage({ kind: 'finished', score: 2 });
    link.events.onMessage({ kind: 'pose', pose: POSE });
    assert.equal(lobby().rival?.pose, null);
  });
});

describe('MultiplayerSession joining from the game', () => {
  it('joins the code the game sends', () => {
    session.handleGameMessage({ type: 'JOIN', code: 'abc234' });
    assert.equal(lastLink().role, 'guest');
    assert.equal(lastLink().code, 'ABC234');
  });

  it('ignores a code that cannot be valid', () => {
    session.handleGameMessage({ type: 'JOIN', code: 'nope' });
    assert.equal(network.links.length, 0);
  });
});

describe('MultiplayerSession invite links', () => {
  /** Let the copy promise settle. */
  const settle = () => new Promise((resolve) => setImmediate(resolve));

  it("copies the host's code and reports it copied", async () => {
    game.mode(2);
    session.handleGameMessage({ type: 'COPY_INVITE' });
    assert.deepEqual(copied, [lastLink().code]);
    assert.equal(lobby().invite, 'none');
    await settle();
    assert.equal(lobby().invite, 'copied');
  });

  it('reports a copy that failed', async () => {
    copyWorks = false;
    game.mode(2);
    session.handleGameMessage({ type: 'COPY_INVITE' });
    await settle();
    assert.equal(lobby().invite, 'failed');
  });

  it('has nothing to copy without a hosted code', () => {
    session.handleGameMessage({ type: 'COPY_INVITE' });
    session.join('ABC234');
    session.handleGameMessage({ type: 'COPY_INVITE' });
    assert.deepEqual(copied, []);
  });

  it('forgets the copy once the lobby changes', async () => {
    game.mode(2);
    session.handleGameMessage({ type: 'COPY_INVITE' });
    session.leave();
    await settle();
    assert.equal(lobby().invite, 'none');
    game.mode(2);
    assert.equal(lobby().invite, 'none', 'a new code starts uncopied');
  });
});
