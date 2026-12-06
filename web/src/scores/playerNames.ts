// Names for the high score table: tidied up, length- and character-checked,
// and screened for inappropriate words.
//
// The words come from maintained open-source lists, not from this repo:
//   - naughty-words: the "List of Dirty, Naughty, Obscene and Otherwise Bad
//     Words" (CC BY 4.0, github.com/LDNOOBW), English plus other languages
//   - badwords-list: the list behind the bad-words package (MIT)
//   - human-names: popular first names, so real names that a list has as
//     slang ("Peter", "Fanny", "Christina") are still allowed (MIT), unless
//     every English word list agrees the name is profane ("Dick")
//   - cuss: English, Spanish, French, Italian and Portuguese words rated by
//     how surely they are profane (MIT, github.com/words/cuss); words rated
//     0 ("butt", "hell") are usually innocent and are left out
// This file only decides how to match them. It sees through the usual
// disguises: capitals, accents, spaces or punctuation between letters
// ("f.u c k"), number-for-letter swaps ("sh1t", "a55"), sound-alike spellings
// ("fvck", "azz"), CamelCase ("BigAnus") and stretched letters ("shiiiit").
// Short words that turn up inside ordinary names ("ass" in "Cassidy", "cum"
// in "Cumberbatch") only count as a whole word, optionally with insulting
// words stuck on ("fatass", "assface"), so those names are still allowed.

import { array as badwordsList } from 'badwords-list';
import { cuss } from 'cuss';
import { cuss as cussEs } from 'cuss/es';
import { cuss as cussFr } from 'cuss/fr';
import { cuss as cussIt } from 'cuss/it';
import { cuss as cussPt } from 'cuss/pt';
import humanNames from 'human-names';
import naughtyWords from 'naughty-words';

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

/**
 * Checks names typed by the player. Building one compiles the word lists
 * into a few large regexes, which takes a moment, so make one and reuse it.
 */
export class NameChecker {
  private readonly anywhere: TermTrie;
  private readonly phrases: TermTrie;
  private readonly insults: InsultGrammar;
  private readonly exemptFirstNames: Set<string>;

  constructor() {
    const terms = blockedTerms();
    this.anywhere = new TermTrie(terms.anywhere);
    this.phrases = new TermTrie(terms.phrases);
    this.insults = new InsultGrammar(terms.words);
    this.exemptFirstNames = firstNamesExemptFromWordLists();
  }

  /** Check a name typed by the player: the tidied name, or why it was refused. */
  check(raw: string): NameCheck {
    const name = tidyName(raw);
    const { min, max } = nameLength();
    if ([...name].length < min) return { ok: false, error: 'Please enter a name.' };
    if ([...name].length > max) {
      return { ok: false, error: `Names can be at most ${max} characters.` };
    }
    if (!/^[\p{L}\p{N} _.'-]+$/u.test(name)) {
      return { ok: false, error: "Use only letters, numbers, spaces and - _ . '" };
    }
    if (this.isInappropriate(name)) return { ok: false, error: inappropriateNameError() };
    return { ok: true, name };
  }

  /** True if the name contains a blocked word, however it is disguised. */
  isInappropriate(name: string): boolean {
    const innocent = (word: string) => knownInnocentWords().includes(word);
    // Each part of the name. A real first name ("Peter", "Christina") or a
    // known-innocent word on its own is set aside, even where a word list
    // has it as slang.
    const setAside = (word: string) => innocent(word) || this.exemptFirstNames.has(word);
    const partBlocked = readings(name, setAside).some(
      (reading) =>
        this.phrases.foundIn(reading.replace(/ /g, '')) ||
        candidates(reading).some((part) => this.anywhere.foundIn(part) || this.insults.matches(part)),
    );
    // The whole name run together, so a first name used as part of an
    // insult ("Big Dick", "DickFace") still counts, unless it is just the name.
    const wholeBlocked = readings(name, innocent).some((reading) => {
      const joined = reading.replace(/ /g, '');
      return !this.exemptFirstNames.has(joined) && this.insults.matches(joined);
    });
    return partBlocked || wholeBlocked;
  }
}

type TrieNode = { letter: string; isEnd: boolean; next: Map<string, TrieNode> };

/**
 * A letter tree of terms, matched with stretched letters: "shit" also
 * matches "shiiiit", but "ass" needs at least two s's.
 */
class TermTrie {
  private readonly root: TrieNode = { letter: '', isEnd: false, next: new Map() };

  constructor(terms: string[]) {
    for (const term of terms) {
      let node = this.root;
      for (const letter of term) {
        let child = node.next.get(letter);
        if (!child) {
          child = { letter, isEnd: false, next: new Map() };
          node.next.set(letter, child);
        }
        node = child;
      }
      node.isEnd = true;
    }
  }

  /** Every position where a term starting at `start` in text can end. */
  endsFrom(text: string, start: number): Set<number> {
    // Every step moves forward through the text, so this always finishes.
    const ends = new Set<number>();
    const stack: [TrieNode, number][] = [[this.root, start]];
    while (stack.length) {
      const [node, pos] = stack.pop()!;
      if (node.isEnd && pos > start) ends.add(pos);
      if (pos >= text.length) continue;
      const letter = text[pos];
      const child = node.next.get(letter);
      if (child) stack.push([child, pos + 1]);
      // A stretched letter: stay on this letter of the term.
      if (node !== this.root && node.letter === letter) stack.push([node, pos + 1]);
    }
    return ends;
  }

  /** True if any term appears anywhere in text. */
  foundIn(text: string): boolean {
    for (let start = 0; start < text.length; start += 1) {
      if (this.endsFrom(text, start).size) return true;
    }
    return false;
  }
}

/**
 * A word made only of blocked short words and insults: optional insulting
 * words in front ("fat", "kissmy"), then blocked words, then optional
 * insulting endings ("face", "s"). E.g. "ass", "fatass", "assface", "cumslut".
 */
class InsultGrammar {
  private readonly words: TermTrie;
  private readonly prefixes = new TermTrie(insultPrefixes());
  private readonly suffixes = new TermTrie(insultSuffixes());

  constructor(words: string[]) {
    this.words = new TermTrie(words);
  }

  matches(text: string): boolean {
    // States are [position, seen a blocked word yet].
    const reached = new Set<string>();
    const queue: [number, boolean][] = [[0, false]];
    while (queue.length) {
      const [pos, seenWord] = queue.shift()!;
      const key = `${pos}:${seenWord}`;
      if (reached.has(key)) continue;
      reached.add(key);
      if (pos === text.length && seenWord) return true;
      for (const end of this.words.endsFrom(text, pos)) queue.push([end, true]);
      const affixes = seenWord ? this.suffixes : this.prefixes;
      for (const end of affixes.endsFrom(text, pos)) queue.push([end, seenWord]);
    }
    return false;
  }
}

/** Popular first names (English, Italian, French, German, Spanish, Dutch). */
function knownFirstNames(): Set<string> {
  const languages = ['En', 'It', 'Fr', 'De', 'Es', 'Nl'] as const;
  const all = languages.flatMap((lang) => humanNames[`all${lang}`]);
  return new Set(all.flatMap((name) => plainLowercase(name).split(/[^a-z]+/).filter(Boolean)));
}

/**
 * First names that are let through even where a word list has them as
 * slang ("Peter", "Fanny", "Randy"): every popular first name except those
 * that all the English word lists agree are profane ("Dick"). One list
 * flagging a name is weak evidence; all of them agreeing is not.
 */
export function firstNamesExemptFromWordLists(): Set<string> {
  const unmistakable = wordsEveryEnglishListBlocks();
  return new Set([...knownFirstNames()].filter((name) => !unmistakable.has(name)));
}

/** Single words that every English word-list package lists as profane. */
export function wordsEveryEnglishListBlocks(): Set<string> {
  const lists: string[][] = [badwordsList, naughtyWords.en ?? [], surelyProfaneCussWords(cuss)];
  const [first, ...others] = lists.map(
    (list) => new Set(list.map((word: string) => plainLowercase(word))),
  );
  return new Set([...first].filter((word) => others.every((list) => list.has(word))));
}

/** Library terms, sorted by how they are matched. */
type BlockedTerms = { anywhere: string[]; words: string[]; phrases: string[] };

/**
 * Every term from the word lists, put in plain-letter form and sorted:
 *   - phrases ("ball sack"): matched with the name's spaces removed;
 *   - long words: matched anywhere, even inside a longer name;
 *   - short words: matched as a whole word (with insult add-ons), since
 *     they hide inside ordinary names.
 */
export function blockedTerms(): BlockedTerms {
  const sorted: BlockedTerms = { anywhere: [], words: [], phrases: [] };
  for (const entry of new Set(libraryWords())) {
    const words = plainLetters(swapLookalikes(plainLowercase(entry), 'i')).split(' ');
    const joined = words.join('');
    if (joined.length < 3) continue;
    if (words.length > 1 && joined.length >= 6) sorted.phrases.push(joined);
    else if (joined.length >= minAnywhereLength()) sorted.anywhere.push(joined);
    else sorted.words.push(joined);
  }
  return sorted;
}

/** Every entry from the word-list packages. */
function libraryWords(): string[] {
  const rated = [cuss, cussEs, cussFr, cussIt, cussPt].flatMap(surelyProfaneCussWords);
  const naughty = wordListLanguages().flatMap((lang) => naughtyWords[lang] ?? []);
  return [...badwordsList, ...naughty, ...rated];
}

/** cuss rates words 0 (often innocent) to 2 (surely profane). */
function minCussSureness(): number {
  return 1;
}

/** The words in one cuss language's ratings that are sure enough to block. */
function surelyProfaneCussWords(ratings: Record<string, number>): string[] {
  return Object.entries(ratings)
    .filter(([, sureness]) => sureness >= minCussSureness())
    .map(([word]) => word);
}

/**
 * Which naughty-words languages to use. The tests check that thousands of
 * real first names still pass with these turned on.
 */
export function wordListLanguages(): string[] {
  return ['en', 'es', 'fr', 'de', 'it', 'pt', 'nl', 'pl'];
}

/** Terms at least this long are blocked even inside a longer word. */
function minAnywhereLength(): number {
  return 6;
}

/** Lowercase, with accents removed. */
function plainLowercase(text: string): string {
  return text.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/ß/g, 'ss');
}

/** Only a-z letters, words separated by single spaces. */
function plainLetters(text: string): string {
  return text.replace(/[^a-z]+/g, ' ').trim();
}

/**
 * The words to check in one reading: each word, and words glued to a
 * neighbour of one or two letters, which undoes spacing-out ("f u c k",
 * "a.n.u.s", "s hit") without merging ordinary names ("Gus Hitchcock").
 */
function candidates(reading: string): string[] {
  const words = reading.split(' ').filter(Boolean);
  const groups: string[] = [];
  words.forEach((word, index) => {
    const previous = words[index - 1];
    if (word === '#') return;
    const glue =
      previous !== undefined && previous !== '#' && (word.length <= 2 || previous.length <= 2);
    if (glue) groups[groups.length - 1] += word;
    else groups.push(word);
  });
  return [...new Set([...words.filter((word) => word !== '#'), ...groups])];
}

/**
 * Every plausible plain-letter reading of a name: lowercase a-z words
 * separated by single spaces. Readings differ in how they treat digits
 * (letter stand-ins, with "1" as "i" or "l", or as gaps between words) and
 * sound-alike spellings ("fvck", "phuck", "azz"). CamelCase is split into
 * words first, so "BigAnus" reads as "big anus".
 */
function readings(name: string, setAside: (word: string) => boolean): string[] {
  const plain = name
    .replace(/(\p{Ll})(\p{Lu})/gu, '$1 $2')
    .replace(/(\p{Lu})(\p{Lu}\p{Ll})/gu, '$1 $2')
    .normalize('NFKD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/ß/g, 'ss')
    // Set aside before any letter swapping, so "Christopher" isn't read
    // as "christofer".
    // A set-aside word becomes a wall ("#") that its neighbours can't be
    // glued across.
    .replace(/\p{L}+/gu, (word) => (setAside(word) ? ' # ' : word));
  const digitReadings = [
    (text: string) => swapLookalikes(text, 'i'),
    (text: string) => swapLookalikes(text, 'l'),
    (text: string) => text.replace(/[0-9]/g, ' '),
  ];
  const spellings = [
    (text: string) => text,
    (text: string) => text.replace(/ph/g, 'f').replace(/v/g, 'u').replace(/z/g, 's'),
  ];
  const all = digitReadings.flatMap((digits) =>
    spellings.map((spell) =>
      spell(digits(plain))
        .replace(/[^a-z#]+/g, ' ')
        .trim(),
    ),
  );
  return [...new Set(all)];
}

/** Replace digits and symbols that stand in for letters. */
function swapLookalikes(text: string, one: string): string {
  const lookalikes: Record<string, string> = {
    '0': 'o',
    '1': one,
    '!': 'i',
    '|': 'l',
    '3': 'e',
    '4': 'a',
    '@': 'a',
    '5': 's',
    $: 's',
    '6': 'g',
    '7': 't',
    '+': 't',
    '8': 'b',
    '9': 'g',
  };
  return [...text].map((char) => lookalikes[char] ?? char).join('');
}

function insultPrefixes(): string[] {
  return [
    'big', 'my', 'ur', 'your', 'yo', 'fat', 'hairy', 'dirty', 'lil', 'little',
    'smelly', 'stinky', 'the', 'mr', 'mrs', 'ms', 'sexy', 'hot', 'eat', 'lick',
    'suck', 'sniff', 'wet', 'huge', 'giant', 'dumb', 'stupid', 'ugly', 'kiss',
    'sweaty', 'juicy', 'sloppy', 'nasty', 'jack', 'bad', 'kick', 'smart', 'lazy',
    'hard', 'gay', 'super', 'mega', 'ultra', 'da', 'teh', 'el', 'la',
  ];
}

function insultSuffixes(): string[] {
  return [
    's', 'es', 'd', 'ed', 'y', 'ie', 'ies', 'z', 'zz', 'hole', 'hub', 'face', 'head', 'lick',
    'licker', 'wipe', 'eater', 'sucker', 'suck', 'man', 'men', 'boy', 'boys',
    'girl', 'girls', 'lord', 'king', 'queen', 'master', 'lover', 'hat', 'clown',
    'bag', 'wad', 'stain', 'monkey', 'muncher', 'nugget', 'crack', 'cheek',
    'cheeks', 'fart', 'job', 'jobs', 'shot', 'lol', 'xd',
    'xx', 'x',
  ];
}

/**
 * Real names and words that contain a blocked word but are innocent, so
 * they are skipped as whole words (e.g. Shital and Dikshit are common
 * Indian names; Scunthorpe is an English town; Cumming and Lynch are
 * surnames). Found by the tests' list of everyday names; popular first
 * names come from human-names instead.
 */
function knownInnocentWords(): string[] {
  return [
    'shital', 'dikshit', 'scunthorpe', 'kuntz', 'hoey', 'shitake', 'shiitake',
    'therapist', 'therapists', 'spicy', 'heroine', 'heroines', 'cumming',
    'cummings', 'lynch', 'butt', 'butts', 'tardy', 'wang', 'dong', 'gaylord',
    'phuc',
  ];
}
