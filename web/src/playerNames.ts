// Names for the high score table: tidied up, length- and character-checked,
// and screened for inappropriate words. Pure functions, tested without a
// browser.
//
// The screen sees through the usual disguises: capitals, accents, spaces or
// punctuation between letters ("f.u c k"), number-for-letter swaps ("sh1t",
// "a55"), and stretched letters ("shiiiit"). Short words that turn up inside
// ordinary names ("ass" in "Cassidy", "cum" in "Cumberbatch") only count as
// a whole word, so those names are still allowed.

export type NameCheck = { ok: true; name: string } | { ok: false; error: string };

/** Shortest and longest name allowed, in characters. */
export function nameLength(): { min: number; max: number } {
  return { min: 1, max: 16 };
}

/** What the player is told when a name is refused for its content. */
export function inappropriateNameError(): string {
  return "That name isn't allowed. Please submit a new name.";
}

/** Trim the ends and squeeze runs of spaces to one. */
export function tidyName(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

/** Check a name typed by the player: the tidied name, or why it was refused. */
export function checkName(raw: string): NameCheck {
  const name = tidyName(raw);
  const { min, max } = nameLength();
  if ([...name].length < min) return { ok: false, error: 'Please enter a name.' };
  if ([...name].length > max) {
    return { ok: false, error: `Names can be at most ${max} characters.` };
  }
  if (!/^[\p{L}\p{N} _.'-]+$/u.test(name)) {
    return { ok: false, error: "Use only letters, numbers, spaces and - _ . '" };
  }
  if (isInappropriate(name)) return { ok: false, error: inappropriateNameError() };
  return { ok: true, name };
}

/** True if the name contains a blocked word, however it is disguised. */
export function isInappropriate(name: string): boolean {
  for (const reading of readings(name)) {
    const words = reading.split(' ').filter(Boolean);
    const joined = words.join('');
    if (blockedAnywhere().some((term) => stretchable(term).test(joined))) return true;
    const wholeWord = blockedAsWord().map((term) => anchored(term));
    if (words.concat(joined).some((word) => wholeWord.some((re) => re.test(word)))) {
      return true;
    }
  }
  return false;
}

/**
 * The name as plain lowercase letters, one version per way of reading its
 * digits ("1" could stand for "i" or "l"). Anything that isn't a letter
 * becomes a space, so "f.u.c.k" reads as the words "f u c k".
 */
function readings(name: string): string[] {
  const plain = name
    .normalize('NFKD')
    .replace(/\p{M}/gu, '')
    .toLowerCase();
  return ['i', 'l'].map((one) =>
    [...plain]
      .map((char) => lookalikes(one)[char] ?? char)
      .join('')
      .replace(/[^a-z]+/g, ' '),
  );
}

/** Digits and symbols that stand in for letters. */
function lookalikes(one: string): Record<string, string> {
  return {
    '0': 'o',
    '1': one,
    '!': 'i',
    '|': 'l',
    '3': 'e',
    '4': 'a',
    '@': 'a',
    '5': 's',
    $: 's',
    '7': 't',
    '+': 't',
    '8': 'b',
    '9': 'g',
  };
}

/** A term whose letters may each be repeated: "shit" also finds "shiiiit". */
function stretchable(term: string): RegExp {
  return new RegExp([...term].map((letter) => `${letter}+`).join(''));
}

function anchored(term: string): RegExp {
  return new RegExp(`^${stretchable(term).source}$`);
}

/** Blocked wherever they appear, even inside a longer name. */
function blockedAnywhere(): string[] {
  return [
    'fuck',
    'fuk',
    'fck',
    'shit',
    'cunt',
    'bitch',
    'bastard',
    'asshole',
    'dickhead',
    'pussy',
    'whore',
    'slut',
    'twat',
    'wank',
    'nigger',
    'nigga',
    'faggot',
    'retard',
    'porn',
    'penis',
    'vagina',
    'dildo',
    'jizz',
    'hitler',
    'motherf',
  ];
}

/** Blocked only as a whole word: they hide inside ordinary names. */
function blockedAsWord(): string[] {
  return [
    'ass',
    'arse',
    'cum',
    'tit',
    'tits',
    'fag',
    'hoe',
    'dick',
    'cock',
    'sex',
    'anal',
    'rape',
    'nazi',
    'kkk',
    'milf',
    'homo',
    'spic',
    'chink',
    'kike',
    'coon',
    'wtf',
    'stfu',
  ];
}
