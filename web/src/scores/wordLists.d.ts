// Word-list packages that ship data without type declarations.

declare module 'naughty-words' {
  /** Word lists keyed by language code, e.g. "en". */
  const lists: Record<string, string[] | undefined>;
  export default lists;
}

declare module 'human-names' {
  /** First names, e.g. allEn (all English names), femaleFr, maleDe. */
  const names: Record<'allEn' | 'allIt' | 'allFr' | 'allDe' | 'allEs' | 'allNl', string[]>;
  export default names;
}
