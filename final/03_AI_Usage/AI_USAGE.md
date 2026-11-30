# AI Usage Report — Board2TeX

- **Course**: ICSP Track A · Fall 2026 · Team Project
- **Team**: TeamXX（提交前把 XX 换成实际队号）
- **Project**: Board2TeX — whiteboard photo → compilable LaTeX
- **Members**: 胡秉善（A，组长）、郭佳欣（B）、陶谱州（C）、李若宸（D）
- **Date**: 2026-12-14
- **Repository**: https://github.com/hbs07/Board2TeX

---

## 1. Summary

AI was used in two clearly separated ways:

1. **Development assistance** — an AI coding agent helped draft the project skeleton,
   integration code and documentation under the team's direction; members implemented
   the algorithms, debugged, wrote tests and made all technical decisions.
2. **Runtime feature** — the application optionally calls a vision-language model
   (Westlake HPC, OpenAI-compatible API) to transcribe handwritten/two-column boards.
   This is a product feature, not code generation; its output is editable and the
   offline path (PaddleOCR + pix2tex) is still available.

No AI-generated code was merged without human review and execution.

---

## 2. AI tools and models used

| Tool / model | Where | Purpose |
|---|---|---|
| OpenCode AI coding agent (Westlake-hosted Qwen / GLM / DeepSeek) | Development | Draft skeletons, integration code, documentation; review suggestions |
| Westlake HPC `Qwen` (vision, OpenAI-compatible `/chat/completions`) | Runtime (optional) | Whole-board → per-line LaTeX JSON for handwriting / two-column photos |

No other AI services were used. Runtime API credentials are stored locally in
`vlm.local.json` (git-ignored) or environment variables, never in the repository.

---

## 3. Scope of AI assistance

| Area | AI involvement | Human verification |
|---|---|---|
| Module skeletons (signatures, type hints, docstrings, placeholders) | Generated from the lead's design | Lead reviewed, ran imports, handed to owners |
| Integration code (`main.py`, `preprocess/pipeline.py`, `gui/main_window.py`, `gui/exporter.py`) | Drafted from confirmed design | Lead verified line by line and ran end-to-end |
| Documentation, slides, speech drafts | Assisted drafting | Team edited and approved |
| Runtime AI recognition (`recog/vlm.py`) | API call + JSON parsing drafted | Tested on real photos; output editable; fallback to local engines |

### What members did themselves

- Image enhancement (`preprocess/enhance.py`), line segmentation and classification
  (`layout/*`), OCR/formula wrappers (`recog/ocr_engine.py`, `recog/formula.py`),
  LaTeX escaping/composition (`recog/postprocess.py`, `compose/builder.py`),
  GUI editing/notes (`gui/*`), evaluation (`eval/*`).
- Debugging (Chinese path handling, Qt/torch DLL order, preview DPR, OCR 3.x fallback),
  test cases and all technical decisions.

Each code file has a named primary owner and a different reviewer; the mapping is
maintained in `docs/03-report/member-guides/代码归属与互审表.md` and checked by
`tools/check_code_ownership.py`.

### 3.1 Estimated percentages of AI involvement (core code)

| Category | Estimated share | Meaning |
|---|---|---|
| AI-generated | **~30%** | produced by AI and used with little or no modification (boilerplate, skeletons, simple wrappers) |
| AI-assisted + member-written | **~70%** | AI-assisted drafts that members reviewed, rewrote, debugged and validated, plus code written without AI |

> The second bucket is intentionally merged (as requested for a compact report), but it
> **still contains AI-assisted work** — it is not a claim that all of it was written
> without AI. These are estimates from file/line-level provenance review, not exact
> authorship attribution; third-party libraries are excluded.

### 3.2 AI usage by major module

| Module | AI-generated | AI-assisted + member-written | Details |
|---|---|---|---|
| `preprocess/` | 40% | 60% | AI drafted loader/CLAHE/Otsu/crop; members wrote gray/CLAHE parts, reviewed and validated |
| `layout/` | 35% | 65% | AI drafted projection/classification; members tuned thresholds on labelled lines |
| `recog/` | 25% | 75% | members wrote the original PaddleOCR wrapper; AI drafted formula/postprocess/engine/VLM, members reviewed |
| `compose/` | 40% | 60% | AI drafted `build_body`/merge helpers; members verified paragraph and page rules |
| `gui/` | 30% | 70% | AI drafted framework/widgets; members implemented editing, notes and verified UX |
| `vault/`, `eval/` | 35% | 65% | AI drafted schema/metrics; members verified metrics and report |
| `tests/`, `tools/` | 45% | 55% | AI drafted tests/scripts; members ran, fixed and approved |

Percentages are per module and rounded; the overall estimate is the weighted figure above.
All AI-assisted code was reviewed and executed by the member responsible and by the
reviewer listed in the ownership table.

---

## 4. Runtime AI feature (vision model)

- **Trigger**: only when the user has configured an API key; `Recognize` uses AI,
  otherwise it falls back to the local pipeline.
- **Input**: the **preprocessed** board image (grayscale/binarized/cropped, black text
  on white), not the raw photo.
- **Prompt**: "Transcribe this blackboard into JSON lines ... one entry per visual line,
  reading order left column then right; type text/formula; LaTeX without `$`."
- **Output**: JSON `{"lines":[{"type","latex"}]}` → converted into the same `Block`
  structure as the local path, so editing/preview/export/notes are shared.
- **Human control**: every line is editable; low-quality formulas can be fixed manually.
- **Fallback**: unset/incorrect key or network failure → local PaddleOCR + pix2tex.
- **Limitations**: handwriting accuracy is model-dependent; complex notation still needs
  manual correction. Images are sent to the configured endpoint only when AI mode is used.

---

## 5. Verification and quality control

- `pytest -q`: **43 fast tests** (contracts, acceptance, metrics, VLM parsing,
  ownership coverage); `pytest -q -m slow`: real end-to-end models.
- Contract tests guard the frozen interfaces (`Region` / `Block` / `Document`).
- Every AI-assisted change was executed and reviewed before commit; commit history is
  available in the repository.
- Cross-review: each `.py` has a primary owner and a different reviewer
  (automatic coverage check).
- All team members have read the modules they own and can explain their inputs,
  outputs and key functions; the Q&A may address individual members.

---

## 6. Data and privacy

- Runtime API key is kept out of version control (`vlm.local.json`, environment variables).
- Only the preprocessed board image is sent, and only for the AI-mode request; the app
  does not upload datasets or evaluation results automatically.
- No student personal data is included in prompts.

---

## 7. Lessons learned

1. AI is useful for boilerplate and structure, but its output must be **run**, not trusted:
   e.g., an OCR version fallback looked reasonable yet crashed on blank lines.
2. Tests are the boundary: contract tests caught interface drift; a real-photo test
   exposed that printed-text models cannot handle handwriting.
3. AI should be a **tool with an off switch**: the local pipeline keeps the demo working
   without network or API cost, and the vision model is optional.

---

## 8. Declaration

We declare that the scope of AI assistance is as described above. AI-generated or
AI-drafted material was reviewed and validated by the responsible member; the algorithms,
debugging, tests and technical decisions were completed by the team. The runtime vision
model is an explicit, user-configurable feature and is documented in the repository README.
