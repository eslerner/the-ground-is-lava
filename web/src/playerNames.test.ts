import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  checkName,
  inappropriateNameError,
  isInappropriate,
  nameLength,
  tidyName,
} from './playerNames.ts';

describe('tidyName', () => {
  it('trims the ends and squeezes inner spaces', () => {
    assert.equal(tidyName('   Lava   Queen  '), 'Lava Queen');
    assert.equal(tidyName('\tAce\n'), 'Ace');
  });
});

describe('checkName', () => {
  it('accepts ordinary names, tidied', () => {
    for (const name of ['Emily', 'Lava Queen', 'xX_Ace_Xx', "O'Neil", 'Zoë', 'Player-2', 'J.R.']) {
      assert.deepEqual(checkName(`  ${name} `), { ok: true, name }, name);
    }
  });

  it('asks for a name when it is empty or only spaces', () => {
    for (const raw of ['', '    ']) {
      assert.deepEqual(checkName(raw), { ok: false, error: 'Please enter a name.' });
    }
  });

  it('refuses names that are too long', () => {
    const { max } = nameLength();
    assert.equal(checkName('a'.repeat(max)).ok, true);
    const tooLong = checkName('a'.repeat(max + 1));
    assert.equal(tooLong.ok, false);
    assert.match(tooLong.ok ? '' : tooLong.error, new RegExp(`${max}`));
  });

  it('counts an accented letter or emoji as one character', () => {
    const { max } = nameLength();
    assert.equal(checkName('é'.repeat(max)).ok, true);
  });

  it('refuses symbols, markup and emoji', () => {
    for (const raw of ['<script>', 'a@b.com', 'hi!!', '🔥🔥', 'semi;colon']) {
      const check = checkName(raw);
      assert.equal(check.ok, false, raw);
      assert.notEqual(check.ok ? '' : check.error, inappropriateNameError(), raw);
    }
  });

  it('refuses an inappropriate name and asks for a new one', () => {
    const check = checkName('shithead');
    assert.deepEqual(check, { ok: false, error: inappropriateNameError() });
    assert.match(inappropriateNameError(), /submit a new name/);
  });
});

describe('isInappropriate', () => {
  it('blocks swear words alone or inside a name', () => {
    for (const name of ['fuck', 'Fuckface', 'BigShit', 'lil bitch', 'TheBastard', 'asshole99']) {
      assert.equal(isInappropriate(name), true, name);
    }
  });

  it('blocks slurs', () => {
    for (const name of ['faggot', 'Retard', 'nigga 1']) {
      assert.equal(isInappropriate(name), true, name);
    }
  });

  it('sees through capitals and accents', () => {
    for (const name of ['FUCK', 'ShIt', 'fück', 'šhít']) {
      assert.equal(isInappropriate(name), true, name);
    }
  });

  it('sees through spacing and punctuation between letters', () => {
    for (const name of ['f u c k', 'f.u.c.k', 's-h-i-t', 'a s s', 'c_u_n_t']) {
      assert.equal(isInappropriate(name), true, name);
    }
  });

  it('sees through numbers standing in for letters', () => {
    for (const name of ['sh1t', 'b1tch', 'a55', 'pr0n p0rn', 'wh0re', 'fvck 5lut']) {
      assert.equal(isInappropriate(name), true, name);
    }
  });

  it('sees through stretched letters', () => {
    for (const name of ['fuuuuck', 'shiiiit', 'asssss', 'diiick']) {
      assert.equal(isInappropriate(name), true, name);
    }
  });

  it('blocks short words when they stand alone', () => {
    for (const name of ['ass', 'Big Ass', 'tit', 'cum', 'Dick', 'nazi', 'rape']) {
      assert.equal(isInappropriate(name), true, name);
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
      assert.equal(isInappropriate(name), false, name);
    }
  });

  it('allows everyday names and gamer tags', () => {
    for (const name of ['Emily', 'Lava Queen', 'Ash', 'Assia', 'Hotshot']) {
      assert.equal(isInappropriate(name), false, name);
    }
  });
});
