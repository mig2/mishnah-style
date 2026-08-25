// Hebrew -> slug transliteration.
//
// The Mishnah source text is fully vocalized, so slugs are derived from the
// nikkud rather than the consonant skeleton. Dagesh hazaq is NOT doubled in
// output (shamai, not shammai) — names where scholarly convention doubles, or
// where the source is defectively spelled, live in NAME_OVERRIDES below.
//
// NOTE: entities/review/index.html carries a standalone copy of this logic.
// Keep the two in sync until that legacy SPA is retired.

const SHEVA = 'ְ', HSEGOL = 'ֱ', HPATAH = 'ֲ', HQAMATS = 'ֳ',
      HIRIQ = 'ִ', TSERE = 'ֵ', SEGOL = 'ֶ', PATAH = 'ַ',
      QAMATS = 'ָ', HOLAM = 'ֹ', HOLAM_VAV = 'ֺ', QUBUTS = 'ֻ',
      DAGESH = 'ּ', SIN_DOT = 'ׂ';

const VOWEL: Record<string, string> = {
  [HIRIQ]: 'i', [TSERE]: 'e', [SEGOL]: 'e', [PATAH]: 'a', [QAMATS]: 'a',
  [HOLAM]: 'o', [HOLAM_VAV]: 'o', [QUBUTS]: 'u',
  [HSEGOL]: 'e', [HPATAH]: 'a', [HQAMATS]: 'o',
};

const MARKS = /[֑-׏]/;
const MARKS_G = /[֑-׏]/g;
const FINAL: Record<string, string> = { 'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ' };

// Rabbinic titles are kept in the slug — רַבָּן was reserved for the Nasi, so
// rabban-gamliel and rabbi-yehuda carry a real distinction. Matched on the
// consonant skeleton so any vocalization works. Spellings are the conventional
// English ones (doubled), not the bare phonetic output.
const TITLES: Record<string, string> = {
  'רבי': 'rabbi',
  'רבן': 'rabban',
  'רב': 'rav',
};

// Names where convention (or defective spelling in the source) beats phonetics.
// Keyed on the form as it appears, or on the form minus its honorific.
export const NAME_OVERRIDES: Record<string, string> = {
  'בֵּית שַׁמַּאי': 'beit-shammai',   // conventional doubling
  'בֵּית הִלֵּל': 'beit-hillel',      // conventional doubling
  'אַבָּא שָׁאוּל': 'abba-shaul',     // conventional doubling
  'משֶׁה': 'moshe',                   // defective holam in source
  'יהוּדָה': 'yehuda',                // defective spelling (place)
  'גָּפֶן': 'gefen',                  // source vocalizes qamats; convention is segol
  'זֵיתָיו': 'zeitav',                // qamats-yod-vav inflection

  // Unvocalized input cannot be transliterated reliably — the vowels simply
  // aren't there. Detection output is always vocalized, so this only affects
  // hand-authored YAML. Add an entry here for any such name.
  'עקיבא': 'akiva',
};

function consonant(letter: string, marks: string, initial: boolean): string | null {
  // dagesh lene: begadkefat is hard word-initially even when the text omits the mark
  const dag = marks.includes(DAGESH) || (initial && 'בכפ'.includes(letter));
  switch (letter) {
    case 'א': return '';
    case 'ע': return '';
    case 'ב': return dag ? 'b' : 'v';
    case 'כ': return dag ? 'k' : 'kh';
    case 'פ': return dag ? 'p' : 'f';
    case 'ש': return marks.includes(SIN_DOT) ? 's' : 'sh';
    case 'ג': return 'g';
    case 'ד': return 'd';
    case 'ה': return 'h';
    case 'ו': return 'v';
    case 'ז': return 'z';
    case 'ח': return 'ch';
    case 'ט': return 't';
    case 'י': return 'y';
    case 'ל': return 'l';
    case 'מ': return 'm';
    case 'נ': return 'n';
    case 'ס': return 's';
    case 'צ': return 'tz';
    case 'ק': return 'k';
    case 'ר': return 'r';
    case 'ת': return 't';
    default: return null;
  }
}

type Unit = [string, string];

// Group each base letter with the marks that follow it.
function units(word: string): Unit[] {
  const out: Unit[] = [];
  for (const ch of word) {
    if (MARKS.test(ch)) { if (out.length) out[out.length - 1][1] += ch; }
    else out.push([FINAL[ch] || ch, '']);
  }
  return out;
}

// Gutturals never take dagesh, so the article's patah lengthens to qamats before them.
const GUTTURAL = 'אהחער';

// Is a word-initial ה the definite article, or part of the root?
// Article:  הַ + dagesh forte  (הַשּׁוּם, הַבַּיִת)   |   הָ/הֶ + guttural (הָאוֹג, הָרִימִין)
// Root:     הַר (patah + resh, no lengthening), הִלֵּל (hiriq)
function stripArticle(u: Unit[]): Unit[] {
  if (u.length < 2 || u[0][0] !== 'ה') return u;
  const m = u[0][1];
  const next = u[1];
  const isArticle =
    (m.includes(PATAH) && next[1].includes(DAGESH)) ||
    ((m.includes(QAMATS) || m.includes(SEGOL)) && GUTTURAL.includes(next[0]));
  return isArticle ? u.slice(1) : u;
}

// `head` marks the first word of a name: only there is the article dropped, so
// הָאוֹג and אוֹג collapse to one slug while har-habayit / yosei-haglili survive.
function translitWord(word: string, head = false): string {
  const u0 = units(word);
  const u = head ? stripArticle(u0) : u0;
  let out = '';

  for (let i = 0; i < u.length; i++) {
    const [L, m] = u[i];
    const prev = u[i - 1];
    const next = u[i + 1];
    const isLast = i === u.length - 1;

    // vav as mater lectionis: holam-vav = o, shuruk (bare dagesh) = u
    if (L === 'ו' && i > 0) {
      if (m.includes(HOLAM) || m.includes(HOLAM_VAV)) { out += 'o'; continue; }
      if (m.includes(DAGESH) && !Object.keys(VOWEL).some(v => m.includes(v))) { out += 'u'; continue; }
    }

    // yod as mater: the preceding vowel already carried it
    if (L === 'י' && !m && prev &&
        (prev[1].includes(HIRIQ) || prev[1].includes(TSERE) || prev[1].includes(SEGOL))) continue;

    // final he is a silent mater
    if (L === 'ה' && isLast && !m) continue;

    // word-final patah (+ optional alef) + yod -> "ai"  (sinai, azzai)
    if (L === 'י' && !m && isLast) {
      const carrier = (prev && prev[0] === 'א' && !prev[1]) ? u[i - 2] : prev;
      if (carrier && carrier[1].includes(PATAH)) { out = out.replace(/a$/, '') + 'ai'; continue; }
    }

    // furtive patah: final ח/ע sounds its vowel *before* the consonant (tofeach)
    if (isLast && (L === 'ח' || L === 'ע') && m.includes(PATAH)) {
      out += 'a' + consonant(L, m, false);
      continue;
    }

    const c = consonant(L, m, i === 0);
    if (c === null) continue;
    out += c;

    let v = '';
    for (const k of Object.keys(VOWEL)) if (m.includes(k)) { v = VOWEL[k]; break; }
    if (v) {
      // tsere/segol before a bare yod -> "ei"
      if ((m.includes(TSERE) || m.includes(SEGOL)) && next && next[0] === 'י' && !next[1]) v = 'ei';
      out += v;
    } else if (m.includes(SHEVA)) {
      // vocal sheva: word-initial, or immediately after another sheva
      if (i === 0 || (prev && prev[1].includes(SHEVA))) out += 'e';
    }
  }
  return out;
}

// Split a leading rabbinic title off the name, if present.
function splitTitle(raw: string): { title: string; rest: string } {
  const words = raw.split(/\s+/).filter(Boolean);
  if (words.length < 2) return { title: '', rest: raw };
  const skeleton = words[0].replace(MARKS_G, '');
  const title = TITLES[skeleton];
  return title ? { title, rest: words.slice(1).join(' ') } : { title: '', rest: raw };
}

export function hebrewToSlug(he: string, overrides: Record<string, string> = NAME_OVERRIDES): string {
  if (!he) return '';
  const raw = he.replace(/[־–—-]/g, ' ').trim();
  // A full-form override wins outright, title and all.
  if (overrides[raw]) return overrides[raw];

  const { title, rest } = splitTitle(raw);

  const body = overrides[rest] ?? rest.split(/\s+/).filter(Boolean)
    .map((w, i) => translitWord(w, i === 0)).join('-');

  return (title ? `${title}-${body}` : body)
    .replace(/-+/g, '-').replace(/^-|-$/g, '').toLowerCase();
}
