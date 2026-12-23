---
name: index-review
description: Review how the book's auto-generated index changed after edits to mass-energy-equivalence.tex (or index-terms.txt), judge whether the changes are good, missing something, or too much, and propose edits to index-terms.txt. Use when the user asks to check, review, or update the index, typically before committing content changes.
---

# Index review

The book (`mass-energy-equivalence.tex`; the filename is a leftover, the book is
a relativistic dynamics + electrodynamics intro) gets its index without any
`\index` commands in the manuscript. `index-terms.txt` holds the rules (syntax
is documented at its top); `index-tools/make-index.py` turns them into cues in a
copy under `index-build/`; `index-tools/fix-ind.py` tidies makeindex output.
The TeXShop engine `index-tools/pdflatex-index.engine` runs it all.

Your job: find what the user's content changes did to the index, judge it,
and propose fixes to `index-terms.txt`. A script picks pages by frequency;
you supply the judgment ("is this page listed for a reason?").

## Hard rules

- **Never edit the .tex.** The user writes the prose. Only `index-terms.txt`
  (and the tools, if something is actually broken) are yours to change, and
  only after the user approves the proposed edits.
- **Never build in the user's folder.** Copy the files you need (the .tex,
  `index-terms.txt`, `index-tools/`, plus any `\input` files and images the .tex
  needs) into a scratch directory and build there. Run the engine with
  `</dev/null`, twice (the index reflects the previous pass):
  `bash index-tools/pdflatex-index.engine mass-energy-equivalence.tex </dev/null`.
  Use pdflatex via the engine, never latexmk.
- **The user handles all git** (no commits, branches, pushes). Reading git is fine.
- In chat: no LaTeX in prose (plain-text math like k = e^φ is fine; LaTeX in
  code blocks is fine). Be concise; tables are welcome. Describe git status in
  words.

## Steps

1. **Find the content changes.** `git diff HEAD -- mass-energy-equivalence.tex index-terms.txt`
   (or against whatever commit the user names). Note which passages were
   added, removed, or reworded, and which sections they're in.
2. **Build old and new indexes.** For the old one, export the committed files
   (`git show HEAD:path`) into one scratch dir; working-tree files into
   another. Build each twice. Check each `index-build/*.log` for lines
   starting with `!` (must be none) and the engine output for the
   `INDEX WARNINGS` banner.
3. **Diff by meaning, not page number.** Inserting text renumbers every later
   page, so a raw diff of the `.ind` files is mostly noise. Instead, for each
   `\index{...}` cue in each generated `index-build/*.tex`, record
   (entry, enclosing section title, a few words of nearby text). Compare
   those sets. Report: entries gained/lost, locators gained/lost per entry,
   locators that moved to a different section, ranges that grew/shrank, new
   or lost sub-entries. Ignore pure renumbering.
4. **Run these checks on the new version** (write quick throwaway scripts in
   scratch; `make-index.py` can be imported for `build_mask`, `sections`,
   `parse_terms`, `phrase_regex`, `locate`):
   - Stale rules: any `WARNING (rule skipped ...)` or `no matches for:` line.
     Usually a reworded sentence under an `@ ~"exact text"` anchor: find
     where the passage went and propose the new anchor text (must occur
     exactly once in the .tex; must not contain ` = `).
   - New `\textbf{...}` terms (outside excluded sections) that no rule's phrase
     matches *as a whole*: candidates for new entries (bold = the user is
     defining something).
   - Entries whose line now has 7+ page locators: should get labeled
     sub-entries (see conventions).
   - New long ranges (5+ pages) on vocabulary words.
   - Hyphenated uses of indexed terms ("Lorenz-gauge", "timelike-separated"):
     phrase matching does not see them unless added as a phrase.
   - Mentions inside math/equation environments are invisible to phrase
     matching; if a changed passage is mostly a display, check it by eye.
5. **Read the changed passages** and judge, for each: does it introduce,
   define, or substantially discuss something that deserves an entry,
   sub-entry, or extra page? Did a rewording make an existing sub-entry label
   inaccurate? Did deleted text take an important locator with it?
6. **Report**, briefly: a table of index changes (entry, change, verdict:
   good / missing / too much / broken), then the concrete edits to
   `index-terms.txt` you propose, each with a one-line reason. Apply them only
   after the user says so, then rebuild twice in scratch and confirm 0 errors,
   no warnings, and show the affected entries as they now read.

## Conventions the user has settled on

- **Use the book's own terms.** Pick the main entry name by what the main text
  actually says; alternatives become "see" via `A | B`. E.g. "mass", not "rest
  mass" (used only in a footnote); "Lorentz transformation, of velocity", not
  "velocity addition". Check the .tex before choosing a name.
- **Pages over "see" for short targets.** fix-ind.py already replaces "see X" by
  X's pages when X has ≤4 locators and no sub-entries; don't add pointless
  sees.
- **Every listed page should be there for a reason.** More than about 6
  unlabeled page numbers is unhelpful: give the entry `[main]` (definition
  only) and move the other worthwhile pages into labeled sub-entries, usually
  with `@ ~"exact text"` anchors; drop pages that don't earn a label. Labels
  must be accurate to the passage (read it; the user catches mislabels, e.g.
  mass is *non*additive).
- **Definitions bold.** A phrase match is a definition only if the phrase is
  the whole `\textbf{...}`; otherwise anchor it with `[def] @ ~"..."`.
- **Ranges** mean sustained discussion. Within a section, nearby mentions chain
  into a range automatically, except for terms found in 20+ sections
  (vocabulary like event, spacetime, energy, momentum, four-vector). Hubs
  that are a whole section's backbone get one section range (e.g. "dyadics,
  125, 215–268") instead of a scatter.
- **Excluded:** Preface (`sec:p`) and Influences (`sec:r`).
- **Decided, don't relitigate:** "energy" and "relativistic energy" stay
  separate (energy, total energy, rest energy are introduced pre-relativity);
  Larmor under "power" is fine; no "gravity" see; no "source event"/"field
  event" entries; "proper velocity (misnomer for celerity)" with see-also, no
  circular sees; the prologue line "This index was compiled with AI
  assistance. Thanks Claude!" stays.
- **Rule-writing gotchas:** an entry can't contain ` = ` (write `$k=…$`);
  unbalanced braces or an odd `$` get the rule skipped with a warning; anchor
  text containing a double quote can't be used (pick other text); `~"..."`
  anchors work even inside excluded sections and footnotes.
