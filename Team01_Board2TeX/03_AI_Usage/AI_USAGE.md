# AI Usage Report — Board2TeX

- **Course**: ICSP Track A · Fall 2026 · Team Project
- **Team**: Team01
- **Project**: Board2TeX — whiteboard photo → compilable LaTeX
- **Members**: 胡秉善（A，组长）、郭佳欣（B）、陶谱州（C）、李若宸（D）
- **Date**: 2026-12-14
- **Repository**: https://github.com/hbs07/Board2TeX

---

## 1. Summary

AI was used in two clearly separated ways:

1. **Development and presentation assistance** — an AI coding agent helped draft the frameworks
   for the project skeleton, integration code and documentation under the team's direction;
   Codex also helped draft A's English slides, edit the speech and merge the four section decks.
   Members completed the implementations, wrote the algorithms, debugged, wrote tests and made
   all technical decisions.
2. **Runtime feature** — the application optionally calls a vision-language model
   (Westlake HPC, OpenAI-compatible API) to transcribe handwritten/two-column boards.
   This is a product feature, not code generation; its output is editable and the
   offline path (PaddleOCR + pix2tex) is still available.

No AI-generated code was merged without members completing, reviewing and running it.

---

## 2. AI tools and models used

| Tool / model | Where | Purpose |
|---|---|---|
| OpenCode AI coding agent (Westlake-hosted Qwen / GLM / DeepSeek) | Development | Draft skeleton/integration/documentation frameworks; review suggestions |
| OpenAI Codex | Presentation preparation | Assisted A's English slides, speech editing, merging the four section decks, and content/consistency checks |
| Westlake HPC `Qwen` (vision, OpenAI-compatible `/chat/completions`) | Runtime (optional) | Whole-board → per-line LaTeX JSON for handwriting / two-column photos |

These were the only AI services used. Runtime API credentials are stored locally
in `vlm.local.json` (git-ignored) or environment variables, never in the repository.

---

## 3. Scope of AI assistance

| Area | AI involvement | Human verification |
|---|---|---|
| Module skeletons (signatures, type hints, docstrings, placeholders) | Generated from the lead's design | Lead reviewed, completed and ran imports before handing to owners |
| Integration code (`main.py`, `preprocess/pipeline.py`, `gui/exporter.py`) | Drafted the framework from the confirmed design | Lead completed, verified line by line and ran end-to-end |
| **`gui/main_window.py`** | **Most of the implementation is AI-generated** (window layout, widget wiring, state transitions, local worker/signals); the lead specified behavior and requested changes | Lead reviewed the generated code, connected it to the real pipeline, fixed Qt/threading and close-order issues, and ran the GUI end-to-end |
| Documentation, slides, speech drafts | Assisted framework drafting; Codex helped draft A's English slides, edit the speech, merge four decks and check consistency | Team edited, completed and approved |
| Presentation materials (A's slides, speech, final deck merge) | Codex-assisted drafting/merging/language polishing | A reviewed the content; team approved the final deck |
| Runtime AI recognition (`recog/vlm.py`) | API call + JSON-parsing framework drafted | Members completed the parsing logic and tested on real photos; output editable; Engine can switch back to local |

### What members did themselves

Members completed the implementations on top of the AI frameworks, and independently did:

- Image enhancement (`preprocess/enhance.py`), line segmentation and classification
  (`layout/*`), OCR/formula wrappers (`recog/ocr_engine.py`, `recog/formula.py`),
  LaTeX escaping/composition (`recog/postprocess.py`, `compose/builder.py`),
  notes/evaluation (`vault/*`, `eval/*`).
- GUI behavior specification, notes/dialog integration, Qt/threading debugging,
  and review of the AI-generated `gui/main_window.py` implementation.
- Debugging (Chinese path handling, Qt/torch DLL order, preview DPR, OCR 3.x fallback),
  test cases and all technical decisions.

Each code file has a named primary owner and a different reviewer; the mapping is
maintained in `docs/03-report/member-guides/代码归属与互审表.md` and checked by
`tools/check_code_ownership.py`.

### 3.1 Estimated percentages of AI involvement (core code)

| Category | Estimated share | Meaning |
|---|---|---|
| AI-generated | **~35%** | produced by AI and used with little or no modification (most of `gui/main_window.py`, boilerplate, skeletons, simple wrappers) |
| AI-assisted + member-written | **~65%** | AI-assisted framework drafts that members completed, reviewed, rewrote, debugged and validated, plus code written without AI |

> The second bucket is merged for a compact report, but it **still contains AI-assisted
> work** — it is not a claim that all of it was written without AI. Estimates come from
> file/line-level provenance review; third-party libraries are excluded.

### 3.2 AI usage by major module

| Module | AI-generated | AI-assisted + member-written | Details |
|---|---|---|---|
| `preprocess/` | 40% | 60% | AI drafted the framework for loader/CLAHE/Otsu/crop; members completed the implementation (incl. gray/CLAHE) and validated |
| `layout/` | 35% | 65% | AI drafted the framework for projection/classification; members completed the implementation and tuned thresholds on labelled lines |
| `recog/` | 25% | 75% | members wrote the original PaddleOCR wrapper; AI drafted the framework for formula/postprocess/engine/VLM, members completed the implementation and reviewed |
| `compose/` | 40% | 60% | AI drafted the framework for `build_body`/merge helpers; members completed the implementation and verified paragraph/page rules |
| `gui/` | 60% | 40% | AI generated most of `gui/main_window.py` (layout, widget wiring, state transitions, worker/signals); members specified behavior, completed notes/dialog integration, fixed Qt/threading issues and verified UX |
| `vault/`, `eval/` | 35% | 65% | AI drafted the framework for schema/metrics; members completed the implementation and verified metrics/report |
| `tests/`, `tools/` | 45% | 55% | AI drafted the framework for tests/scripts; members completed, ran, fixed and approved |

Percentages are per module and rounded; the overall estimate is the weighted figure above.
All AI-assisted code was reviewed and executed by the member responsible and by the
reviewer listed in the ownership table.

---

## 4. Runtime AI feature (vision model)

- **Trigger**: the GUI **Engine** selector is set to **AI**, or to **Auto** while an
  API key is configured. **Local** forces PaddleOCR + pix2tex; Auto without a key
  also falls back to Local.
- **Latency**: AI is slower than local inference once the local models are warm,
  because every page is uploaded and inferred remotely; an 11-line handwritten
  board took about 10 s. The first local run can be slower while models load.
- **Input**: the **preprocessed** board image (grayscale/binarized/cropped, black text
  on white), not the raw photo.
- **Prompt**: "Transcribe this blackboard into JSON lines ... one entry per visual line,
  reading order left column then right; type text/formula; LaTeX without `$`."
- **Output**: JSON `{"lines":[{"type","latex"}]}` → converted into the same `Block`
  structure as the local path, so editing/preview/export/notes are shared.
- **Human control**: every line is editable; low-quality formulas can be fixed manually.
- **Fallback**: with no key, Auto uses local PaddleOCR + pix2tex, and Local always does.
  If an AI request fails, the current document is kept and an error is shown.
- **Limitations**: handwriting accuracy is model-dependent; complex notation still needs
  manual correction. Images are sent to the configured endpoint only when AI mode is used.

---

## 5. Lessons learned

1. AI is useful for boilerplate and structure, but its output must be **run**, not trusted:
   e.g., an OCR version fallback looked reasonable yet crashed on blank lines.
2. Tests are the boundary: contract tests caught interface drift; a real-photo test
   exposed that printed-text models cannot handle handwriting.
3. AI should be a **tool with an off switch**: the local pipeline keeps the demo working
   without network or API cost, and the vision model is optional.
