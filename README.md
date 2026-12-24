# A Gentle Introduction to Relativistic Dynamics And Electromagnetism

This is a long paper (or short book) on relativistic dynamics and electromagnetism that I’ve been working on for some time, written in LaTeX. Feel free to download the [PDF](https://drive.google.com/file/d/0BzbijOFcLYkTSWJ5R0s5U1ZMYWM/view?usp=sharing&resourcekey=0-VMvPOHPxyPgNhBhy-7ZcDQ). Disclaimer: I am not a physicist.

Note to self: when making changes to the List of Symbols (or when building the PDF for the first time after a fresh install, before the git-ignored `nomencl`-related `.nlo` and `.nls` files have been generated), compiling the PDF requires first running `pdflatex` on the document, then running the terminal command below, and finally running `pdflatex` again.

```bash
makeindex mass-energy-equivalence.nlo -s nomencl.ist -o mass-energy-equivalence.nls
```

Index: the first line of the `.tex` makes TeXShop build with the `pdflatex-index` engine, which generates the index from `index-terms.txt` (rule syntax is explained at the top of that file) and also runs the `makeindex` step above automatically. On a new Mac, run `index-tools/install-texshop-engine.sh` once and restart TeXShop. For the index to be in sync with the text, run the PDF-build twice after each change (each change to the `.tex` file even!).

Front cover: the artwork is pre-rendered, so it doesn't slow down every build. `cover-art.tex` is its source; typesetting it (on its own, with plain `pdflatex`) produces `cover-art.pdf`, which `cover.tex` places on page 1 of the book. To change the cover, edit `cover-art.tex`, typeset it, rebuild the book, and commit both `cover-art.tex` and `cover-art.pdf` (the latter is excepted from the `*.pdf` rule in `.gitignore`).
