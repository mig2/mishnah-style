// Run with: npm test   (node --test --experimental-strip-types)

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { hebrewToSlug } from './translit.ts';

function check(name: string, cases: [string, string][]) {
  test(name, () => {
    for (const [he, want] of cases) {
      assert.equal(hebrewToSlug(he), want, `${he} -> expected "${want}"`);
    }
  });
}

check('keeps the rabbinic title in the slug', [
  ['רַבִּי אֱלִיעֶזֶר', 'rabbi-eliezer'],
  ['רַבָּן גַּמְלִיאֵל', 'rabban-gamliel'],
  ['רַבִּי טַרְפוֹן', 'rabbi-tarfon'],
  ['רַבִּי מֵאִיר', 'rabbi-meir'],
  ['רַבִּי נָתָן', 'rabbi-natan'],
]);

check('rabbi and rabban are distinguished', [
  ['רַבָּן גַּמְלִיאֵל', 'rabban-gamliel'],
  ['רַבָּן שִׁמְעוֹן בֶּן גַּמְלִיאֵל', 'rabban-shimon-ben-gamliel'],
  ['רַבִּי שִׁמְעוֹן', 'rabbi-shimon'],
]);

check('people with no title get no prefix', [
  ['בֶּן עַזַּאי', 'ben-azai'],       // never ordained
  ['בֶּן זוֹמָא', 'ben-zoma'],
  ['בֹעַז', 'boaz'],
  ['טָבִי', 'tavi'],
  ['נַחוּם הַלַּבְלָר', 'nachum-halavlar'],
]);

check('an internal be-rabbi is not treated as a title', [
  ['רַבִּי אֱלִיעֶזֶר בְּרַבִּי צָדוֹק', 'rabbi-eliezer-berabi-tzadok'],
]);

check('reads vowels rather than the consonant skeleton', [
  ['מִצְרַיִם', 'mitzrayim'],
  ['שִׁקְמוֹנָה', 'shikmona'],
  ['הַר הַבַּיִת', 'har-habayit'],
  ['רִמּוֹנִים', 'rimonim'],
  ['עֲנָבִים', 'anavim'],
]);

check('drops a leading definite article', [
  ['הַמִּקְדָּשׁ', 'mikdash'],      // patah + dagesh forte
  ['הַשּׁוּם', 'shum'],
  ['הַנְּטוֹפָה', 'netofa'],
  ['הַבְּצָלִים', 'betzalim'],
  ['הָאוֹג', 'og'],                // qamats before guttural
  ['הָרִימִין', 'rimin'],
]);

check('article-stripped forms collapse with their bare variants', [
  ['הָאוֹג', 'og'], ['אוֹג', 'og'],
  ['הַשּׁוּם', 'shum'], ['שׁוּם', 'shum'],
  ['הַנְּטוֹפָה', 'netofa'], ['נְּטוֹפָה', 'netofa'],
  ['הַבְּצָלִים', 'betzalim'], ['בְּצָלִים', 'betzalim'],
]);

check('word-initial he that is NOT the article is kept', [
  ['הַר הַבַּיִת', 'har-habayit'],  // patah + resh, no lengthening -> root
  ['בֵּית הִלֵּל', 'beit-hillel'],   // hiriq -> never the article
]);

check('articles inside a name are preserved', [
  ['רַבִּי יוֹסֵי הַגְּלִילִי', 'rabbi-yosei-haglili'],
  ['רַבִּי נְחוּנְיָא בֶּן הַקָּנָה', 'rabbi-nechunya-ben-hakana'],
  ['לִשְׁכַּת הַגָּזִית', 'lishkat-hagazit'],
  ['בֵית הַמִּדְרָשׁ', 'beit-hamidrash'],
  ['נַחוּם הַלַּבְלָר', 'nachum-halavlar'],
]);

check('vav as mater lectionis (holam = o, shuruk = u)', [
  ['בֶּן זוֹמָא', 'ben-zoma'],
  ['דּוּפְרָה', 'dufra'],
  ['שׁוּם', 'shum'],
  ['פּוֹל', 'pol'],
]);

check('yod as mater; tsere/segol + yod = ei', [
  ['בֵּית לֶחֶם', 'beit-lechem'],
  ['רַבִּי יוֹסֵי', 'rabbi-yosei'],
  ['זֵיתִים', 'zeitim'],
]);

check('dagesh lene: begadkefat hard word-initially, soft otherwise', [
  ['בֹעַז', 'boaz'],       // initial bet -> b, not v
  ['כַרְתִּי', 'karti'],    // initial kaf -> k, not kh
  ['פִשְׁתָּן', 'pishtan'],  // initial pe  -> p, not f
  ['חַרְדָּל', 'chardal'],
]);

check('shin vs sin', [
  ['יִשְׂרָאֵל', 'yisrael'],
  ['שְׂעוֹרִים', 'seorim'],
  ['שְׁקֵדִים', 'shekedim'],
]);

check('word-final patah + yod = ai', [
  ['סִּינַי', 'sinai'],
  ['בֶּן עַזַּאי', 'ben-azai'],
]);

check('furtive patah on final het/ayin', [
  ['טוֹפֵחַ', 'tofeach'],
  ['בְנוֹת שׁוּחַ', 'benot-shuach'],
  ['רַבִּי יְהוֹשֻׁעַ', 'rabbi-yehoshua'],
]);

check('mid-word yod is not treated as final -ai', [
  ['זַיִת', 'zayit'],
  ['יַיִן', 'yayin'],
]);

check('dagesh hazaq is NOT doubled by default', [
  ['רִמּוֹנִים', 'rimonim'],   // mem
  ['כַּמּוֹן', 'kamon'],
  ['חִטִּין', 'chitin'],
  ['הַלּוּף', 'luf'],          // lamed, after the article is dropped
]);

check('override table wins over phonetics', [
  ['בֵּית שַׁמַּאי', 'beit-shammai'],
  ['בֵּית הִלֵּל', 'beit-hillel'],
  ['אַבָּא שָׁאוּל', 'abba-shaul'],
  ['משֶׁה', 'moshe'],
  ['גָּפֶן', 'gefen'],
]);

check('override applies to the body, title still prefixed', [
  ['רַבִּי יְהוּדָה', 'rabbi-yehuda'],
  ['יהוּדָה', 'yehuda'],
]);

check('multi-word names', [
  ['רַבִּי נְחוּנְיָא בֶּן הַקָּנָה', 'rabbi-nechunya-ben-hakana'],
  ['רַבִּי אֶלְעָזָר בֶּן עֲזַרְיָה', 'rabbi-elazar-ben-azarya'],
  ['רַבָּן שִׁמְעוֹן בֶּן גַּמְלִיאֵל', 'rabban-shimon-ben-gamliel'],
  ['לִשְׁכַּת הַגָּזִית', 'lishkat-hagazit'],
  ['אֶרֶץ יִשְׂרָאֵל', 'eretz-yisrael'],
]);

test('empty input is safe', () => {
  assert.equal(hebrewToSlug(''), '');
});

test('never emits leading/trailing or doubled hyphens', () => {
  for (const he of ['רַבִּי יוֹסֵי הַגְּלִילִי', 'בֵּית קֹדֶשׁ הַקָּדָשִׁים', ' מִצְרַיִם ']) {
    const s = hebrewToSlug(he);
    assert.ok(!/^-|-$|--/.test(s), `${he} -> "${s}"`);
  }
});
