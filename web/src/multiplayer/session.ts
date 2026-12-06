// The page's side of a two-player game: makes or joins a lobby when the game
// asks, relays race progress between the players, and keeps a LobbySnapshot
// that the game reads. The network is injected, so this runs in tests too.

import type { Difficulty } from '../scores/highScores.ts';
import { newJoinCode, normalizeJoinCode } from './joinCode.ts';
import {
  idleLobby,
  parseGameMessage,
  parsePeerMessage,
  type LobbyRole,
  type LobbySnapshot,
  type PeerMessage,
} from './protocol.ts';
import { freshRival, newRace, raceOutcome, type RaceStart } from './race.ts';

/** One open connection to the other player (or to the lobby awaiting them). */
export interface PeerLink {
  send(message: PeerMessage): void;
  close(): void;
}

/** What a PeerLink reports back. */
export interface LinkEvents {
  /** Registered with the PeerJS server (a host's code is now live). */
  onOpen(): void;
  /** The other player is connected. */
  onConnected(): void;
  onMessage(data: unknown): void;
  /** The other player went away. */
  onDisconnected(): void;
  onError(message: string): void;
}

export interface PeerNetwork {
  /** Listen under a join code; accepts one guest at a time. */
  host(code: string, events: LinkEvents): PeerLink;
  /** Connect to the host of a join code. */
  join(code: string, events: LinkEvents): PeerLink;
}

export type SessionOptions = {
  network: PeerNetwork;
  random: () => number;
  /** Copy an invite link for this join code to the clipboard. */
  copyInvite: (code: string) => Promise<void>;
  /** Called with every new lobby snapshot. */
  onChange: (lobby: LobbySnapshot) => void;
};

/** Status and outcome follow from the rest of the snapshot. */
function settle(lobby: LobbySnapshot): LobbySnapshot {
  const outcome = lobby.start ? raceOutcome(lobby.myScore, lobby.rival) : null;
  const together = lobby.status === 'ready' || lobby.status === 'racing';
  if (!together) return { ...lobby, outcome };
  const racing = lobby.start !== null && outcome === null;
  return { ...lobby, outcome, status: racing ? 'racing' : 'ready' };
}

export class MultiplayerSession {
  private readonly network: PeerNetwork;
  private readonly random: () => number;
  private readonly copy: (code: string) => Promise<void>;
  private readonly onChange: (lobby: LobbySnapshot) => void;
  private current: LobbySnapshot = idleLobby();
  private link: PeerLink | null = null;
  /** Bumped per connection, so events from a closed one are ignored. */
  private generation = 0;

  constructor(options: SessionOptions) {
    this.network = options.network;
    this.random = options.random;
    this.copy = options.copyInvite;
    this.onChange = options.onChange;
  }

  get lobby(): LobbySnapshot {
    return this.current;
  }

  /** Act on a message the game posted. */
  handleGameMessage(data: unknown): void {
    const message = parseGameMessage(data);
    if (message === null) return;
    switch (message.type) {
      case 'PLAYER_MODE':
        if (message.players === 1) this.leave();
        else this.host();
        return;
      case 'START_REQUEST':
        this.requestStart(message.difficulty);
        return;
      case 'PROGRESS':
        if (this.inRace()) {
          this.link?.send({ kind: 'progress', score: message.score, lives: message.lives });
        }
        return;
      case 'POSE':
        if (this.inRace()) this.link?.send({ kind: 'pose', pose: message.pose });
        return;
      case 'JOIN':
        this.join(message.code);
        return;
      case 'COPY_INVITE':
        this.copyInvite();
        return;
      case 'GAME_OVER':
        this.finish(message.score);
        return;
    }
  }

  /** Join the game with this code; false if it isn't a valid code. */
  join(input: string): boolean {
    const code = normalizeJoinCode(input);
    if (code === null) return false;
    this.connect('guest', code);
    return true;
  }

  /** Leave any lobby (back to 1 player). */
  leave(): void {
    this.closeLink();
    this.set(idleLobby());
  }

  private host(): void {
    if (this.current.role === 'host') return;
    this.connect('host', newJoinCode(this.random));
  }

  private connect(role: Exclude<LobbyRole, 'none'>, code: string): void {
    this.closeLink();
    const generation = this.generation;
    const live =
      <A extends unknown[]>(handler: (...args: A) => void) =>
      (...args: A) => {
        if (generation === this.generation) handler(...args);
      };
    const events: LinkEvents = {
      onOpen: live(() => {
        if (role === 'host') this.update({ status: 'waiting' });
      }),
      onConnected: live(() =>
        this.update({ status: 'ready', start: null, rival: null, myScore: null }),
      ),
      onMessage: live((data: unknown) => this.handlePeerMessage(data)),
      onDisconnected: live(() => this.handleDisconnect()),
      onError: live((message: string) => this.fail(message)),
    };
    this.set({ ...idleLobby(), role, code, status: 'connecting' });
    this.link = role === 'host' ? this.network.host(code, events) : this.network.join(code, events);
  }

  private handlePeerMessage(data: unknown): void {
    const message = parsePeerMessage(data);
    if (message === null) return;
    const { role, rival } = this.current;
    switch (message.kind) {
      case 'start-request':
        if (role === 'host') this.startRace(message.difficulty);
        return;
      case 'start':
        if (role === 'guest') this.beginRace(message.race);
        return;
      case 'progress':
        if (rival && !rival.finished) {
          this.update({ rival: { ...rival, score: message.score, lives: message.lives } });
        }
        return;
      case 'pose':
        if (rival && !rival.finished) this.update({ rival: { ...rival, pose: message.pose } });
        return;
      case 'finished':
        this.update({
          rival: { ...(rival ?? freshRival()), score: message.score, lives: 0, finished: true },
        });
        return;
    }
  }

  private requestStart(difficulty: Difficulty): void {
    if (this.current.status !== 'ready') return;
    if (this.current.role === 'host') this.startRace(difficulty);
    else this.link?.send({ kind: 'start-request', difficulty });
  }

  /** Host only: start a race for both players. */
  private startRace(difficulty: Difficulty): void {
    if (this.current.status !== 'ready') return;
    const race = newRace(difficulty, this.random);
    this.link?.send({ kind: 'start', race });
    this.beginRace(race);
  }

  private beginRace(race: RaceStart): void {
    this.update({ status: 'racing', start: race, rival: freshRival(), myScore: null });
  }

  /** Host only: copy an invite link, then show the game how it went. */
  private copyInvite(): void {
    const { role, code } = this.current;
    if (role !== 'host' || code === null) return;
    const generation = this.generation;
    const note = (invite: LobbySnapshot['invite']) => {
      if (generation === this.generation) this.update({ invite });
    };
    this.copy(code).then(
      () => note('copied'),
      () => note('failed'),
    );
  }

  private inRace(): boolean {
    return this.current.start !== null && this.current.myScore === null;
  }

  /** This player is out: remember the score and tell the rival. */
  private finish(score: number): void {
    if (!this.inRace()) return;
    this.link?.send({ kind: 'finished', score });
    this.update({ myScore: score });
  }

  private handleDisconnect(): void {
    const rival = this.current.rival && { ...this.current.rival, connected: false };
    if (this.current.role === 'host') {
      this.update({ status: 'waiting', rival });
      return;
    }
    this.closeLink();
    this.update({ role: 'none', status: 'error', rival, error: 'The other player left.' });
  }

  private fail(message: string): void {
    this.closeLink();
    this.set({ ...this.current, role: 'none', status: 'error', error: message });
  }

  private closeLink(): void {
    this.generation += 1;
    this.link?.close();
    this.link = null;
  }

  private update(patch: Partial<LobbySnapshot>): void {
    this.set({ ...this.current, ...patch });
  }

  private set(lobby: LobbySnapshot): void {
    this.current = settle(lobby);
    this.onChange(this.current);
  }
}
