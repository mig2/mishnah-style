# Deriving the *Psak* from the Mishnah via Bartenura & Rambam — a reusable procedure

**Goal.** For any `{masechet, perek}` (or a single mishnah, or a whole masechet), determine **which voice in the mishnah the halacha follows**, *as stated by the two primary perushim* — Bartenura and Rambam's Commentary on the Mishnah — falling back to the *kelalei pesika* only where both are silent.

This is a **read-the-stated-psak** task, not an independent psika. Both commentators almost always close a mishnah with an explicit ruling phrase; the job is to extract it, attach it to the right tanna, and flag the cases that don't resolve to one named voice.

---

## 0. Parameters

| Param | Meaning | Example |
|---|---|---|
| `MASECHET` | tractate, Sefaria spelling | `Shekalim` |
| `SEDER` | its order (needed only for Route B paths) | `Moed` |
| `PEREK` | chapter, 1-indexed | `4` |
| `MISHNAH` | optional: single mishnah or range; else whole perek | `4:3` or *(all)* |
| `COMMENTATORS` | default | `Bartenura`, `Rambam` |

JSON is 0-indexed: **chapter array index = `PEREK − 1`**, mishnah index = `mishnah − 1`.

---

## 1. Acquire the texts

You need three texts for the perek: **Mishnah** (Hebrew + English), **Bartenura** (Hebrew), **Rambam on Mishnah** (Hebrew — this is the standard Hebrew translation of his Judeo-Arabic original).

### Route A — Sefaria v3 API *(preferred; use whenever `www.sefaria.org` is reachable)*

Endpoint: `https://www.sefaria.org/api/v3/texts/{tref}` — see `https://developers.sefaria.org/reference/get-v3-texts`.

Tref construction (URL-encode spaces as `%20`):
- Mishnah, whole perek → `Mishnah Shekalim 4`
- Bartenura, one mishnah → `Bartenura on Mishnah Shekalim 4.1`
- Rambam, one mishnah → `Rambam on Mishnah Shekalim 4.1`

```bash
# Mishnah, whole chapter, both languages, tags stripped:
curl -s "https://www.sefaria.org/api/v3/texts/Mishnah%20Shekalim%204?version=hebrew&version=english&return_format=text_only"
# Commentary, per mishnah (safe default — see note):
curl -s "https://www.sefaria.org/api/v3/texts/Bartenura%20on%20Mishnah%20Shekalim%204.1?version=hebrew&return_format=text_only"
```

Read the text from `data["versions"][0]["text"]`.

**Note on granularity.** A chapter-level ref for a *commentary* (depth-3 text) may resolve to only the first mishnah's comments. Safe default: get `N` = number of mishnayot from the Mishnah chapter array, then **loop the commentary per mishnah** `…{PEREK}.{k}` for `k = 1..N`. (For the Mishnah text itself a chapter ref correctly returns all segments.)

### Route B — pinned GitHub mirror *(sandbox fallback; validated)*

Why this exists: Sefaria's reader pages are JavaScript-rendered (a raw fetch returns only the page shell), constructed API URLs are refused by the fetch tool's URL-allowlist, and the live corpus now lives in a Google Cloud bucket that the sandbox can't reach. **But** `raw.githubusercontent.com` *is* reachable, and the corpus lived in the `Sefaria/Sefaria-Export` repo as JSON until it was migrated to the bucket on **2026-03-25**. Any commit before that date still has the full `json/` tree.

Pinned known-good commit (last README change before migration, 2022-04-26):
```
b6151d978a4735940eeb59e3401e3a782522db72
```
(Any pre-2026-03-25 commit works; these classical texts don't change. If a text is missing at this commit, pick a later pre-migration commit.)

Path templates (note: the Mishnah text sits **directly** under the seder; the commentaries sit under a **`Commentary/`** mid-folder):
```
json/Mishnah/Seder {SEDER}/Mishnah {MASECHET}/English/merged.json
json/Mishnah/Seder {SEDER}/Mishnah {MASECHET}/Hebrew/merged.json
json/Mishnah/Commentary/Bartenura/Seder {SEDER}/Bartenura on Mishnah {MASECHET}/Hebrew/merged.json
json/Mishnah/Commentary/Rambam/Seder {SEDER}/Rambam on Mishnah {MASECHET}/Hebrew/merged.json
```

Self-contained fetch + parse + psak-flag script (set the three variables at top):

```python
import json, re, urllib.parse, urllib.request

MASECHET, SEDER, PEREK = "Shekalim", "Moed", 4          # <-- edit these
COMMIT = "b6151d978a4735940eeb59e3401e3a782522db72"
BASE = f"https://raw.githubusercontent.com/Sefaria/Sefaria-Export/{COMMIT}"

def get(path):
    url = BASE + "/" + urllib.parse.quote(path)
    return json.load(urllib.request.urlopen(url))["text"]

paths = {
 "mishnah_he": f"json/Mishnah/Seder {SEDER}/Mishnah {MASECHET}/Hebrew/merged.json",
 "mishnah_en": f"json/Mishnah/Seder {SEDER}/Mishnah {MASECHET}/English/merged.json",
 "bart":       f"json/Mishnah/Commentary/Bartenura/Seder {SEDER}/Bartenura on Mishnah {MASECHET}/Hebrew/merged.json",
 "rambam":     f"json/Mishnah/Commentary/Rambam/Seder {SEDER}/Rambam on Mishnah {MASECHET}/Hebrew/merged.json",
}
data = {k: get(p) for k, p in paths.items()}

strip = lambda t: re.sub("<[^>]+>", "", t).replace("&nbsp;", " ").strip()
PSAK = re.compile(r'(ו?אין הלכה כ|ו?הלכה כ|וכן הלכה|פסק ההלכה|תנאי ב"ד|רואה אני)')
flat = lambda x: x if isinstance(x, list) else [x]

ci = PEREK - 1
mhe, men = data["mishnah_he"][ci], data["mishnah_en"][ci]
for i in range(len(mhe)):
    print(f"\n===== {MASECHET} {PEREK}:{i+1} =====")
    print("[HE]", strip(mhe[i]))
    print("[EN]", strip(men[i]))
    for name in ("bart", "rambam"):
        segs = [strip(s) for s in flat(data[name][ci][i]) if strip(s)]
        for s in segs:
            tag = "  <<< PSAK" if PSAK.search(s) else ""
            print(f"  [{name}]{tag}", s)
```

If a path 404s, the **seder is wrong** — re-check Appendix A, or brute-force the six sedarim (`Zeraim, Moed, Nashim, Nezikin, Kodashim, Tahorot`) with a HEAD request until one returns 200.

---

## 2. Parse & align — and the traps

- `text` → list of chapters; chapter → list of mishnayot; **a commentary's mishnah → a list of comment-snippets** (each is a *dibur hamatchil* + comment). Always `strip()` HTML and `&nbsp;`.
- **The psak usually lives in the *last* snippet** of a mishnah's comment-list. Scan from the end first.
- **Rambam batching:** Rambam sometimes folds several mishnayot into one comment and parks the psak at the end of the run. If a mishnah's Rambam entry is empty or has no ruling, check the preceding/following entry.
- **Index drift:** if commentary mishnah-count ≠ Mishnah mishnah-count, some editions split/merge a mishnah. Align by matting *dibur hamatchil* to the mishnah's opening words, not by raw index.
- **The R' Elazar / R' Eliezer girsa trap** (live in Shekalim 4:7–8): these are *different* tannaim and editions confuse them. Trust the perush's own girsa note (Bartenura flags it explicitly in Shekalim 4:8) over the bare text.

---

## 3. Identify the dispute (who are the voices?)

Scan the **Hebrew mishnah** for structure:
- Named opinions: `ר' X אומר`, `אמר X`, `אמר לו X`.
- Anonymous majority markers: `וחכמים אומרים`, `אמרו לו`, `אמרו` (these = *Chachamim* / *rabbim*).
- **Stam** = a single anonymous ruling with no named dissent → there is nothing to decide; the answer is *halacha k'stam mishnah*. Note it and move on (the perushim will carry no ruling phrase).

Record: the disputants, and the precise point of contention (one clause).

---

## 4. Extract the psak — *primary evidence*

Match these phrases in each commentator's comments:

| Hebrew | Meaning | How to resolve |
|---|---|---|
| `הלכה כ…` / `וכן הלכה כ…` | halacha follows **X** | X is the followed voice |
| `אין הלכה כ…` | halacha does **not** follow X | → the **complement**: if two voices, the other one (usually T"K/stam); if >2, look for a further phrase |
| `וכן הלכה` (no name) | "and so is the law" | refers to the ruling just described in that comment — read the antecedent |
| `פסק ההלכה … תנאי ב"ד` | the psak is a **standing court enactment** | the dispute is resolved by communal *takkanah*, **not** by adopting one tanna — say so explicitly |
| `רואה אני את דברי X` | "I prefer X's words" | a *meta-preference* (e.g. R' Akiva in Shek. 4:7); record it, then check whether a later voice (e.g. R' Papyas) refines or is said *not to* dissent |

Do this **per commentator**. Then compare:
- **They agree** (the common case) → report the shared ruling.
- **They diverge** → flag it explicitly; quote both operative phrases.

For `אין הלכה כ…` always state the inferred complement out loud ("→ therefore like the Chachamim / stam"), since the followed voice is implicit.

---

## 5. Fallback — *kelalei pesika* (only when **both** perushim are silent)

Use these to *explain* a stated psak, or to fill a genuine gap. They are secondary here; the perush's explicit phrase always wins.

- *Stam mishnah* → halacha k'stam.
- *Yachid* vs *rabbim* (Chachamim) → like the **rabbim**.
- *Machloket* then *stam* in the same mishnah → like the *stam*.
- Named-pair defaults: **R' Meir vs R' Yehuda → Yehuda**; **R' Yehuda vs R' Yose → Yose**; **R' Yose vs R' Shimon → Yose**; **R' Yose vs R' Meir → Yose**; *halacha k'R' Akiva mei'chavero* (vs a single colleague).
- Caution: these defaults are **routinely overridden** by an explicit perush (e.g. Shekalim 4:6 rules like **Ben Azzai against R' Akiva**). Never let a rule override a stated psak.

---

## 6. Caveats to surface in the output (when applicable)

- **Applicability:** much of *Kodashim*, *Tehorot*, and Temple-administration tractates (incl. Shekalim) is **not halacha l'maaseh today** — "the halacha follows" means the codified/theoretical ruling.
- **No Bavli:** all of *Zeraim* (except Berakhot), all of *Tehorot* (except Niddah), plus **Shekalim, Eduyot, Avot, Middot, Kinnim** (and largely *Tamid*) have no Babylonian Gemara. There the psak in these perushim leans on the **Yerushalmi / Tosefta / Rambam's own reasoning** rather than Bavli-derived rules — state this once at the top.

---

## 7. Output format

**(a) Compact table**, one row per mishnah:

| Mishnah | The dispute (voices) | Bartenura | Rambam | Governing logic |
|---|---|---|---|---|

- "Bartenura"/"Rambam" cells = the operative Hebrew phrase (e.g. `כר' עקיבא`, `אין הלכה כאבא שאול`).
- "Governing logic" = the *kelal* or mechanism (e.g. *halacha k'R' Akiva mei'chavero*; *tnai beit din*; *stam mishnah*).
- For *stam* / no-dispute rows: dispute = "—", ruling cells = "no psak phrase".

**(b) Mishnah-by-mishnah prose**, one short paragraph each:
> *direction* (e.g. "like R' Akiva, against R' Yishmael") → the point of dispute in one sentence → each commentator's operative phrase (Hebrew + gloss) → the governing *kelal* → any flag (girsa trap, enactment-not-tanna, override of a default rule, Bartenura/Rambam conflict).

**(c)** If `Bartenura` and `Rambam` ever conflict in the perek, call it out at the top.

---

## Appendix A — tractate → seder (for Route B paths)

Sefaria seder folder is `Seder {SEDER}`.

- **Zeraim:** Berakhot, Peah, Demai, Kilayim, Sheviit, Terumot, Maasrot, Maaser Sheni, Challah, Orlah, Bikkurim
- **Moed:** Shabbat, Eruvin, Pesachim, Shekalim, Yoma, Sukkah, Beitzah, Rosh Hashanah, Taanit, Megillah, Moed Katan, Chagigah
- **Nashim:** Yevamot, Ketubot, Nedarim, Nazir, Sotah, Gittin, Kiddushin
- **Nezikin:** Bava Kamma, Bava Metzia, Bava Batra, Sanhedrin, Makkot, Shevuot, Eduyot, Avodah Zarah, Avot, Horayot
- **Kodashim:** Zevachim, Menachot, Chullin, Bekhorot, Arakhin, Temurah, Keritot, Meilah, Tamid, Middot, Kinnim
- **Tahorot:** Kelim, Oholot, Negaim, Parah, Tahorot, Mikvaot, Niddah, Makhshirin, Zavim, Tevul Yom, Yadayim, Uktzin

Both Bartenura and Rambam cover the entire Mishnah, so every tractate above has both commentaries.

## Appendix B — psak-phrase glossary

`הלכה כ / וכן הלכה כ` follows X · `אין הלכה כ` not X (take complement) · `וכן הלכה` "so is the law" (read antecedent) · `פסק ההלכה` "the ruling is" · `תנאי בית דין` court enactment · `רואה אני את דברי` "I prefer the words of" · `מסקנא` conclusion.

## Appendix C — the kelalim, one line each

stam→stam · yachid vs rabbim→rabbim · machloket+stam→stam · Meir/Yehuda→Yehuda · Yehuda/Yose→Yose · Yose/Shimon→Yose · Yose/Meir→Yose · Akiva vs one colleague→Akiva. **All overridable by an explicit perush.**
