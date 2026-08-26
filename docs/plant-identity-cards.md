# Mishnah Plant Identity Card Playbook

How to research a plant mentioned in the Mishnah, record the findings in its entity file, and produce a bilingual illustrated PDF identity card.

Adapted for this repository. The research standards are the substance of this document; the storage and production details are specific to the entities pipeline here.

---

## 1. Objective

For each plant mentioned in the Mishnah:

1. Identify the plant using Mishnaic, Talmudic, rabbinic, linguistic, historical, botanical, ecological and scientific evidence.
2. Clearly distinguish between:
   - a secure identification;
   - a probable identification;
   - a possible but disputed identification;
   - an identification that cannot currently be made responsibly.
3. If the identification is sufficiently secure, produce a plant identity card.
4. Write the card in English first and Hebrew second.
5. Produce a real, verified PDF containing the analysis, a properly attributed photograph, and practical identification features.

**Do not turn an uncertain proposal into a definitive identification merely to complete the card.** `identification.confidence: indeterminate` is a legitimate outcome, and it means no card is produced.

## 2. Where the work is stored

Research findings live in the plant's entity file, not in the card. The card is a rendering of the entity file.

```
entities/data/plants/<slug>.yaml     the researched entity
entities/schema/plant.schema.json    the contract
output/pdf/<Slug>_<Taxon>_Identity_Card.pdf   the deliverable
```

`entities/data/plants/chitah.yaml` (wheat) is the worked exemplar. Read it before starting a new plant.

To begin, you need at minimum the plant name as it appears in the Mishnah and a tractate/chapter/mishnah reference — for example `חלתית, טבול יום א:א`. Detection output in `entities/detect/proposals-*.json` supplies both.

Any prior analysis — an earlier conversation, a document, notes — is **source material, not authority**. Its claims and citations must still be checked.

## 3. Required output

- A thorough identification analysis.
- A stated identification confidence.
- A plant identity card.
- English content first, Hebrew content second.
- A photograph of the proposed plant, attributed.
- A practical field-identification guide.
- Source notes.
- A source-critical warning wherever a citation or claim remains uncertain.
- A visually verified PDF.

## 4. Research workflow

### Step 1 — Preserve the exact ancient name

Record in `term`:

- the consonantal Hebrew spelling (`he`);
- vocalized forms where securely attested;
- variant spellings in manuscripts or printed editions (`manuscript_variants`);
- transliteration (`transliteration`);
- related Aramaic, Syriac, Arabic, Greek, Latin, Persian or Akkadian forms (`cognates`).

**Do not silently replace the Mishnaic word with its proposed modern identification.**

Note that `term.cognates.arabic` is the *ancient* cognate; `names.arabic` is the *modern* Arabic plant name. They are different fields for different purposes.

### Step 2 — Verify the Mishnah passage

The formatted masechtot in `masechot/` are the local copy of record, verified word-for-word against Sefaria. Check the passage there and record the exact reference, the Hebrew phrase, an accurate English gloss, and what the passage actually establishes.

A halakhic relationship does not establish botanical kinship. A plant listed as food, medicine, spice, weed, tree, vegetable or a diverse kind may be classified by use rather than by modern taxonomy.

Record verified passages under `evidence.rabbinic` with `confirmed: true` and a note saying what was checked against what.

### Step 3 — Check rabbinic sources

As relevant: Tosefta, Bavli, Yerushalmi, early midrashim, geonic literature, Rashi, Maimonides' Commentary on the Mishnah, the Arukh, medieval commentators, later rabbinic plant identifications, and traditional Arabic or Judeo-Arabic glosses.

For each citation:

1. Confirm the cited work, tractate, chapter, folio or halakhah actually exists.
2. Confirm the plant name appears there.
3. Separate the primary text from a commentator's explanation.
4. Quote only what is needed.
5. Do not repeat a citation from an earlier analysis without checking it.

If a citation cannot be verified, record it with `confirmed: false` and a note saying so, or omit it. **Never present an unverified citation as verified.**

### Step 4 — Linguistic analysis

Investigate roots, ancient loanwords, phonetic change, spelling variants, cognates, continuity into modern Hebrew or Arabic, and possible confusion between similar premodern common names.

State whether the linguistic evidence supports a genus, a species, a plant product or a traded commodity. An ancient name may denote a resin rather than one biological species.

Record under `evidence.linguistic`.

### Step 5 — Compare historical botanical identifications

Consult specialist works where available: Löw, *Die Flora der Juden*; Zohary; Feliks; Amar; regional floras; scholarly articles on rabbinic realia.

Record competing identifications fairly, with the evidence for and against each. Each becomes a claim under `identification.candidates` or `evidence.historical_botany`, carrying its own `asserted_by` and `confidence`.

### Step 6 — Verify modern taxonomy

Use authoritative databases: Plants of the World Online (Kew), World Flora Online, Flora of Israel Online, accepted regional floras, peer-reviewed taxonomic literature.

Check the accepted name, synonyms, family, native range, whether the name covers one species or several traded source species, and whether the illustrated species actually matches the identification.

Scientific names are italicized; genus capitalized, species epithet lowercase.

### Step 7 — Assess confidence

Set `identification.confidence`:

| Value | Meaning |
|---|---|
| `secure` | Rabbinic, linguistic, historical and botanical evidence converge, with no serious competitor. |
| `probable` | Evidence strongly favours one identification, but the ancient text does not fix the modern species. |
| `disputed` | Two or more plausible identifications remain, or the evidence conflicts. |
| `indeterminate` | Insufficient evidence for a responsible card. **Do not produce a card.** |

When the genus is probable but the species uncertain, say exactly that in `identification.rank_caveat`. A photograph of one modern species is then **illustrative, not proof** — set `illustrative: true` on the image.

## 5. Identity-card contents

### A. Names and classification
Mishnaic name, transliteration, common English name, accepted scientific name, botanical family, modern Hebrew name, regional names, the plant part denoted if the term means a resin/gum/root/fruit/fibre/spice/commodity rather than the whole plant, and the confidence rating.

### B. Mishnaic and halakhic context
Exact reference, the passage, an English gloss, why the plant is mentioned, its halakhic function, and related rabbinic passages. From `evidence.rabbinic`, `appearances` and `usage.halachic`.

### C. Identification discussion
Talmudic and rabbinic evidence, medieval interpretations, linguistic evidence, historical-botanical scholarship, modern scientific evidence, alternative identifications, and the final conclusion with its degree of certainty.

### D. Botanical description → `botany`
Growth form; life form; roots, bulbs, tubers or rhizomes; stem; leaves; flowers or cones; fruit and seed; size; texture; colour; scent; taste only where safely documented; distinguishing features.

### E. Life cycle and seasonality → `phenology`
Germination, vegetative growth, flowering, fruiting, dormancy, harvest, and variation by geography, rainfall and elevation.

### F. Uses → `usage`
Separate culinary, agricultural, textile/industrial, ritual, perfumery, pharmacological, traditional medicine and modern researched uses.

Distinguish historical practice from demonstrated effectiveness. Include a concise `safety` warning for toxic, irritant, psychoactive, allergenic or medicinal plants. **Never give unqualified treatment advice.**

### G. Geography and ecology → `ecology`
Native range, modern distribution, occurrence in the Land of Israel, habitat, soil, moisture, elevation, climate, wild/cultivated/naturalized/imported status, ancient trade routes where the item was imported, and conservation status.

### H. Field-identification guide → `field_marks`
Short practical features someone could inspect: leaf arrangement and shape, stem form, flower structure and colour, fruit or seed shape, underground organs, resin or sap, smell, habitat, season, and likely look-alikes with how to tell them apart.

**Do not encourage uprooting, cutting, tasting or smelling a potentially dangerous or protected plant.**

## 6. Image requirements

At least one clear photograph, recorded in `media.images[]`. The schema **requires** `url`, `creator` and `license`, so an unattributed image cannot reach a card.

The photograph should show diagnostically useful features, depict the correct species or be explicitly marked `illustrative: true`, be sharp enough for print, and come from a lawful, reusable source with human-readable attribution.

Good sources: Wikimedia Commons, botanical gardens, government flora sites, original photographs.

Where the ancient term denotes a product, consider including both the living plant and the resin, fruit, seed, fibre or spice — use the `role` field to distinguish them.

**Never use an unrelated attractive photograph merely because it belongs to the same genus.**

## 7. Bilingual requirements

Every prose field is a `{en, he}` pair. The Hebrew must be a genuine adaptation, not a shortened summary, preserving all material names, the confidence rating, the rabbinic and linguistic reasoning, the botanical description, uses and safety notes, geography and season, field marks, image attribution, and every source-critical qualification.

### Hebrew typography

- Use a font containing Hebrew glyphs. `Arial Hebrew Scholar` handles nikkud well and is present on macOS.
- Apply true right-to-left ordering; right-align Hebrew headings, body text, lists and tables.
- **Wrap every Latin run inside Hebrew text in a bidi isolate, including trailing punctuation and authority abbreviations.** An unwrapped `L.` after an isolated binomial renders as `.L Triticum aestivum`. This is the single most common defect.
- Check punctuation, numbers, scientific names and parentheses visually — not by reading the source.
- Reversed Hebrew, detached diacritics, black squares and garbled Arabic are all defects, never acceptable.

## 8. PDF design

A polished A4 document suitable for study, teaching, printing and archiving.

**English pages:** title and subtitle; hero photograph; identity table; identification summary and confidence; Mishnaic, rabbinic and linguistic evidence; botanical profile; uses and safety; geography and seasonality; field guide; sources and qualifications.

**Hebrew pages:** the same substantive structure.

Use consistent margins, clear hierarchy, restrained colours drawn from the plant, legible body text, padded tables, captions attached to their images, page numbers and a consistent footer.

Avoid near-empty pages, orphaned headings, clipped paragraphs, awkwardly split tables, stretched photographs, tiny citations, and decoration that obscures information.

## 9. Production workflow

```bash
python3 scripts/kb-card.py --slug chitah          # YAML -> HTML -> PDF
python3 scripts/kb-card.py --slug chitah --verify # + rasterise and check every page
```

1. Confirm the entity file validates: `python3 scripts/kb-validate.py`.
2. Generate the card.
3. Reopen the finished PDF programmatically.
4. Confirm the page count and that text is extractable.
5. Render every page to PNG.
6. **Inspect every rendered page visually.** Automated checks catch missing glyphs and overflow; they do not catch bad line breaks, awkward pagination or wrong-looking Hebrew.
7. Correct defects and render again.
8. Deliver only the verified final PDF.

## 10. Mandatory visual-quality checklist

- [ ] No clipped text.
- [ ] No overlapping text, tables or images.
- [ ] No black squares or missing glyphs.
- [ ] Correct English spelling.
- [ ] Correct Hebrew spelling and direction.
- [ ] Scientific names italicized and correctly capitalized.
- [ ] Photograph sharp and undistorted.
- [ ] Caption matches the photograph.
- [ ] Image attribution readable.
- [ ] Tables within margins.
- [ ] Headings with their content.
- [ ] No accidental blank or near-empty page.
- [ ] Consistent footers and page numbers.
- [ ] English before Hebrew.
- [ ] All required content present in both languages.
- [ ] Source-critical qualifications preserved in translation.

## 11. Accuracy safeguards

**A short request is not the full requirement.** A prompt may be only a plant name and a reference. The standards in this document still apply.

**Do not discard earlier analysis.** Where a prior document contains the substantive work, use it as the content basis. Do not silently replace it with a different essay.

**Do not preserve errors silently.** Earlier analysis may contain invented tractates, wrong folio numbers, inaccurate quotations, obsolete taxonomy or unwarranted certainty. Preserve the intended argument, but correct or flag what is unreliable.

**Distinguish genus-level identification from species-level illustration.** If the ancient name probably means *Iris* but does not prove *Iris atropurpurea*, label the photograph as an illustrative Israeli species.

**Distinguish the organism from the commodity.** For חלתית the ancient item is asafoetida resin, and commercial asafoetida may come from more than one *Ferula* species. Describe both the plant and the traded product, and set `term_type: product`.

**A working, verified file is part of completion.** Do not report that a PDF was created without opening it, rendering it and looking at it.

## 12. Definition of done

1. The ancient reference has been checked against `masechot/`.
2. The identification and its alternatives have been analysed.
3. Confidence has been stated honestly, with unverified citations marked `confirmed: false`.
4. All applicable identity-card sections are present in the entity file.
5. English and Hebrew are both complete.
6. The image is correct and attributed.
7. The entity file validates against the schema.
8. Every PDF page has been rendered and visually inspected.
9. All layout and Hebrew-direction defects have been corrected.
10. The final PDF opens and its text is extractable.
