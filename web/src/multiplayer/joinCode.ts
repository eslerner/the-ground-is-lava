// Join codes: six easy-to-read characters a host shares with a friend, either
// spoken/typed or inside an invite link (?join=CODE). Each code maps to the
// host's PeerJS id.

/** Letters and digits that can't be mixed up with each other (no 0/O, 1/I/L). */
export function joinCodeAlphabet(): string {
  return 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
}

export function joinCodeLength(): number {
  return 6;
}

/** The URL query parameter an invite link carries its code in. */
export function joinParameter(): string {
  return 'join';
}

/** A fresh random join code. random returns numbers in [0, 1), like Math.random. */
export function newJoinCode(random: () => number): string {
  const alphabet = joinCodeAlphabet();
  let code = '';
  for (let i = 0; i < joinCodeLength(); i += 1) {
    code += alphabet[Math.floor(random() * alphabet.length)];
  }
  return code;
}

/**
 * A typed or pasted code, tidied (any case, spaces and dashes allowed), or
 * null if it can't be a join code.
 */
export function normalizeJoinCode(input: string): string | null {
  const code = input.toUpperCase().replace(/[\s-]/g, '');
  const alphabet = joinCodeAlphabet();
  const valid =
    code.length === joinCodeLength() && [...code].every((c) => alphabet.includes(c));
  return valid ? code : null;
}

/** The PeerJS id the host of this code registers under. */
export function peerIdFor(code: string): string {
  return `the-ground-is-lava-${code}`;
}

/** This page's address with the join code added, to send to a friend. */
export function inviteLink(pageUrl: string, code: string): string {
  const url = new URL(pageUrl);
  url.searchParams.set(joinParameter(), code);
  url.hash = '';
  return url.toString();
}

/** The join code in an invite link, or null if it has none (or a bad one). */
export function joinCodeFromUrl(pageUrl: string): string | null {
  const code = new URL(pageUrl).searchParams.get(joinParameter());
  return code === null ? null : normalizeJoinCode(code);
}
