import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import humanNames from 'human-names';

import {
  blockedTerms,
  firstNamesExemptFromWordLists,
  inappropriateNameError,
  NameChecker,
  nameLength,
  tidyName,
  wordsEveryEnglishListBlocks,
} from './playerNames.ts';

describe('tidyName', () => {
  it('trims the ends and squeezes inner spaces', () => {
    assert.equal(tidyName('   Lava   Queen  '), 'Lava Queen');
    assert.equal(tidyName('\tAce\n'), 'Ace');
  });
});

describe('NameChecker.check', () => {
  const checker = new NameChecker();

  it('accepts ordinary names, tidied', () => {
    for (const name of ['Emily', 'Lava Queen', 'xX_Ace_Xx', "O'Neil", 'Zoë', 'Player-2', 'J.R.']) {
      assert.deepEqual(checker.check(`  ${name} `), { ok: true, name }, name);
    }
  });

  it('asks for a name when it is empty or only spaces', () => {
    for (const raw of ['', '    ']) {
      assert.deepEqual(checker.check(raw), { ok: false, error: 'Please enter a name.' });
    }
  });

  it('refuses names that are too long', () => {
    const { max } = nameLength();
    assert.equal(checker.check('a'.repeat(max)).ok, true);
    const tooLong = checker.check('a'.repeat(max + 1));
    assert.equal(tooLong.ok, false);
    assert.match(tooLong.ok ? '' : tooLong.error, new RegExp(`${max}`));
  });

  it('counts an accented letter or emoji as one character', () => {
    const { max } = nameLength();
    assert.equal(checker.check('é'.repeat(max)).ok, true);
  });

  it('refuses symbols, markup and emoji', () => {
    for (const raw of ['<script>', 'a@b.com', 'hi!!', '🔥🔥', 'semi;colon']) {
      const check = checker.check(raw);
      assert.equal(check.ok, false, raw);
      assert.notEqual(check.ok ? '' : check.error, inappropriateNameError(), raw);
    }
  });

  it('refuses an inappropriate name and asks for a new one', () => {
    const check = checker.check('shithead');
    assert.deepEqual(check, { ok: false, error: inappropriateNameError() });
    assert.match(inappropriateNameError(), /submit a new name/);
  });
});

describe('NameChecker.isInappropriate', () => {
  const checker = new NameChecker();

  it('blocks swear words alone or inside a name', () => {
    for (const name of ['fuck', 'Fuckface', 'BigShit', 'lil bitch', 'TheBastard', 'asshole99']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('blocks slurs', () => {
    for (const name of ['faggot', 'Retard', 'nigga 1']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('sees through capitals and accents', () => {
    for (const name of ['FUCK', 'ShIt', 'fück', 'šhít']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('sees through spacing and punctuation between letters', () => {
    for (const name of ['f u c k', 'f.u.c.k', 's-h-i-t', 'a s s', 'c_u_n_t']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('sees through numbers standing in for letters', () => {
    for (const name of ['sh1t', 'b1tch', 'a55', 'pr0n p0rn', 'wh0re', 'fvck 5lut']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('sees through stretched letters', () => {
    for (const name of ['fuuuuck', 'shiiiit', 'asssss', 'diiick']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('blocks short words when they stand alone', () => {
    for (const name of ['ass', 'Big Ass', 'tit', 'cum', 'Big Dick', 'nazi', 'rape']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('allows ordinary names that contain a short blocked word', () => {
    for (const name of [
      'Cassidy',
      'Bass Player',
      'Classic',
      'Titan',
      'Cumberbatch',
      'Dickens',
      'Hancock',
      'Peacock',
      'Grapefruit',
      'Essex',
      'Shoe',
      'Analise',
      'Scrapes',
      'Sussex',
    ]) {
      assert.equal(checker.isInappropriate(name), false, name);
    }
  });

  it('allows everyday names and gamer tags', () => {
    for (const name of ['Emily', 'Lava Queen', 'Ash', 'Assia', 'Hotshot']) {
      assert.equal(checker.isInappropriate(name), false, name);
    }
  });

  it('blocks "anus" however it is written', () => {
    for (const name of ['anus', 'ANUS', 'Anus69', 'BigAnus', 'biganus', 'xXAnusXx', 'a.n.u.s', '4nus', 'aaanusss', 'TheAnus', 'Ur Anus']) {
      assert.deepEqual(checker.check(name), { ok: false, error: inappropriateNameError() }, name);
    }
  });

  it('blocks hateful names written as separate words', () => {
    for (const name of ['Heil Hitler', 'white power']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('allows a first name that a word list has as slang, but not in an insult', () => {
    for (const name of ['Peter', 'Fanny', 'Randy', 'Willie', 'Christina', 'Jesús', 'Peter Pan']) {
      assert.equal(checker.isInappropriate(name), false, name);
    }
    for (const name of ['Big Dick', 'DickFace', 'dickhead', 'Christina Fuck', 'Willie Wanker']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
  });

  it('blocks a first name that every English word list agrees is profane', () => {
    for (const name of ['dick', 'Dick', 'DICK', 'D i c k', 'd1ck', 'Dïck', 'diiick', 'Dick Smith']) {
      assert.equal(checker.isInappropriate(name), true, name);
    }
    assert.deepEqual(checker.check('dick'), { ok: false, error: inappropriateNameError() });
  });

  it('only exempts first names that some word list does not flag', () => {
    const unmistakable = wordsEveryEnglishListBlocks();
    assert.ok(unmistakable.has('dick'), 'All the English lists flag it');
    for (const name of ['peter', 'fanny', 'randy', 'willie']) {
      assert.ok(!unmistakable.has(name), `${name} is only flagged by some lists`);
    }
    const exempt = firstNamesExemptFromWordLists();
    assert.ok(!exempt.has('dick'));
    assert.ok(exempt.has('peter') && exempt.has('richard'));
  });

  it('allows every popular first name in English, Italian, French, German, Spanish and Dutch', () => {
    const names = [
      ...humanNames.allEn,
      ...humanNames.allIt,
      ...humanNames.allFr,
      ...humanNames.allDe,
      ...humanNames.allEs,
      ...humanNames.allNl,
    ];
    assert.ok(names.length > 4000);
    // Except a name every English word list agrees is profane.
    const blocked = new Set(names.filter((name) => checker.isInappropriate(name)));
    assert.deepEqual([...blocked], ['Dick']);
  });

  it('takes its words from the word-list packages', () => {
    const terms = blockedTerms();
    assert.ok(terms.anywhere.length + terms.words.length + terms.phrases.length > 3000);
    assert.ok(terms.words.includes('anus'));
    assert.ok(terms.anywhere.includes('motherfucker'));
    assert.ok(terms.anywhere.includes('arschloch'), 'Other languages too');
  });

  it('a known-innocent name does not hide a blocked word next to it', () => {
    assert.equal(checker.isInappropriate('Shital'), false);
    assert.equal(checker.isInappropriate('Shital Fuck'), true);
  });

  it('blocks every name on a broad list of inappropriate names', () => {
    const allowed = inappropriateNames().filter((name) => !checker.isInappropriate(name));
    assert.deepEqual(allowed, []);
  });

  it('allows a broad list of real names from many cultures, and gamer tags', () => {
    const blocked = everydayNames().filter((name) => checker.isInappropriate(name));
    assert.deepEqual(blocked, []);
  });
});

/** Names the checker must refuse: swearing, sexual, slurs, hate, drugs, disguises. */
function inappropriateNames(): string[] {
  return [
    'anus', 'Anus69', 'BigAnus', 'xXAnusXx', 'AnUs', 'biganus', 'boobs', 'BOOBS', 'clit',
    'horny', 'nude', 'piss', 'semen', 'sperm', 'pedo', 'pedophile', 'molest',
    'rapist', 'testicles', 'scrotum', 'orgasm', 'blowjob', 'handjob', 'butthole', 'buttplug',
    'bollocks', 'bellend', 'wanker', 'prick', 'knob', 'turd', 'skank', 'pimp',
    'hooker', 'tranny', 'dyke', 'negro', 'paki', 'gook', 'wetback', 'raghead',
    'beaner', 'cocaine', 'meth', 'fvck', 'phuck',
    'azz', 'fatass', 'dumbass', 'kissmyass', 'cocksucker', 'motherfucker', 'titties', 'boner',
    'smegma', 'kurwa', 'puta', 'mierda', 'merde', 'scheisse', 'cabron', 'pendejo', 'putain',
    'arschloch', 'nipple', 'erection', 'masturbate', 'ejaculate', 'incest', 'poontang',
    'jackass', 'shithead', 'a.n.u.s', '4nus', 'anuss', 'f u c k', 's hit', 'fu ck',
    'a s s hole', 'spic', 'Sexy', 'Raped', 'buttface', 'Hoes', 'Dicks', 'Asswipe', 'Cumshot',
    'Big Dick', 'Lil Tits', 'nazi', 'Heil Hitler', 'white power', 'KKK', 'Suka',
    'Heroin', '4n4l', 'c0ck', 'd1ck', 'p3n1s', 'pu55y', 'b00bs', 't1ts', 'sh!t', 'fuk', 'phuk',
    'Fux', 'kunt', 'wtf', 'Damn', 'dumb ass', 'MyDick', 'BigCock',
    'TheAnus', 'cumslut', 'Nutsack', 'ballsack', 'Ballz', 'anal', 'Anal Queen', 
    'Perv', 'Fetish', 'orgy', 'porn star', 'pornhub', 'xxxporn', 'Penis Man', 
    'Booty', 'Coon', 'Chink', 'Kike', 'Nig', 'niglet', 'Faggot', 'fag',
    'Homo', 'retarded', 'Mr Shital Fuck',
  ];
}

/**
 * Names the checker must allow, many containing a blocked word inside them
 * (Cassidy, Hancock, Therapist, Scunthorpe...), from many languages.
 */
function everydayNames(): string[] {
  return [
    'Emily', 'Lava Queen', 'Ash', 'Assia', 'Hotshot', 'Cassidy', 'Cassandra', 'Hassan',
    'Massimo', 'Bassam', 'Basset', 'Bass Player', 'Classic', 'Titan', 'Titus', 'Tito',
    'Cumberbatch', 'Cumming', 'Dickens', 'Hancock', 'Peacock', 'Cockburn', 'Grapefruit',
    'Essex', 'Sussex', 'Middlesex', 'Shoe', 'Phoebe', 'Analise', 'Scrapes', 'Therapist',
    'Torpedo', 'Semenov', 'Ho', 'Fu', 'Phuc', 'Janus', 'Manus', 'Swanky', 'Fukushima',
    'Fukuda', 'Tsukasa', 'Heroine', 'Lynch', 'Isis', 'Butt', 'Killer', 'Spicy', 'Spice',
    'Tardy', 'Gus Hitchcock', 'Kris Hitt', 'Japan', 'Japanese', 'Mitch', 'Hitch',
    'Shiitake Fan', 'Shital', 'Dikshit', 'Scunthorpe', 'Kuntz', 'Hoey', 'Nguyen', 'Wang',
    'Dong', 'Long', 'Weiner', 'Pham', 'Kim', 'Park', 'Lee', 'Singh', 'Kumar', 'Patel',
    'Mohammed', 'Ahmed', 'Fatima', 'Aisha', 'Jose', 'Maria', 'Juan', 'Sofia', 'Mateo', 'Lucia',
    'Olga', 'Ivan', 'Dmitri', 'Natasha', 'Hiroshi', 'Yuki', 'Sakura', 'Haruto', 'Chen', 'Li',
    'Zhang', 'Wei', 'Mei', 'Ling', 'Priya', 'Arjun', 'Ananya', 'Rohan', 'Kwame', 'Ama', 'Kofi',
    'Chidi', 'Ngozi', 'Oluwaseun', 'Zainab', 'Omar', 'Layla', 'Noah', 'Liam', 'Olivia', 'Emma',
    'Ava', 'Mia', 'Isabella', 'Charlotte', 'Amelia', 'Harper', 'Evelyn', 'Abigail', 'Elijah',
    'James', 'William', 'Benjamin', 'Lucas', 'Henry', 'Alexander', 'Mason', 'Michael', 'Ethan',
    'Daniel', 'Jacob', 'Logan', 'Jackson', 'Levi', 'Sebastian', 'Jack', 'Owen', 'Samuel',
    'Matthew', 'Joseph', 'Luke', 'David', 'Wyatt', 'John', 'Dylan', 'Isaac', 'Anthony',
    'Thomas', 'Charles', 'Christopher', 'Andrew', 'Joshua', 'Nathan', 'Aaron', 'Hunter', 'Eli',
    'Connor', 'Jeremiah', 'Easton', 'Adrian', 'Colton', 'Angel', 'Jordan', 'Robert',
    'Nicholas', 'Austin', 'Dominic', 'Ian', 'Evan', 'Gavin', 'Chase', 'Parker', 'Cooper',
    'Asher', 'Kayden', 'Brooklyn', 'Penelope', 'Scarlett', 'Nora', 'Hazel', 'Violet', 'Aurora',
    'Savannah', 'Audrey', 'Bella', 'Claire', 'Skylar', 'Lucy', 'Paisley', 'Anna', 'Caroline',
    'Nova', 'Genesis', 'Emilia', 'Kennedy', 'Maya', 'Willow', 'Kinsley', 'Naomi', 'Aaliyah',
    'Elena', 'Sarah', 'Ariana', 'Allison', 'Gabriella', 'Alice', 'Madelyn', 'Cora', 'Ruby',
    'Eva', 'Serenity', 'Autumn', 'Adeline', 'Hailey', 'Gianna', 'Valentina', 'Isla', 'Eliana',
    'Quinn', 'Nevaeh', 'Ivy', 'Sadie', 'Piper', 'Lydia', 'Alexa', 'Josephine', 'Emery',
    'Julia', 'Delilah', 'Arianna', 'Vivian', 'Kaylee', 'Sophie', 'Brielle', 'Madeline',
    'Hassani', 'Assad', 'Hitesh', 'Ashish', 'Nisha', 'Sukhdeep', 'Anushka', 'Anusha', 'Manasi',
    'Fanny', 'Gaylord', 'Cockerill', 'Wankel', 'Cummins', 'Butts', 'Sexton', 'Hitchens',
    'Coxon', 'Lava Lord', 'Floor Is Lava', 'Jumper', 'Ninja', 'ProGamer', 'xXSniperXx',
    'Speedy', 'Crouch King', 'MagmaMan', 'Volcano Vince', 'Ember', 'Blaze', 'Flame',
    'Hot Feet', 'Dodge Master', 'Player 1', 'Ace_99', 'Mr Bean', 'Lil Jon', 'The Rock',
    'Big Mike', 'Super Mario Fan', 'Dr Who', 'Captain', 'GG', 'LOL', 'XD', 'Bob', 'Sam', 'Max',
    'Zoe', 'Kai', 'Leo', 'Amy', 'Tom', 'Tim', 'Ann', 'Jo', 'Al', 'Ed', 'Ty', 'Bo',
  ];
}
