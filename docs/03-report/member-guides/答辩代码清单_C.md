# 答辩代码清单 · C（陶谱州 · 识别与合成）

> 你负责：文字（PaddleOCR mobile）/ 公式（pix2tex）封装、LaTeX 转义清洗、Block 合成。
> 答辩目标：能解释**一行图怎么变成一个 Block**，以及**文字/公式为什么要分开处理**。

---

## 0. 先懂这些（所有人共用）

```
B 的 Region {"image", "type", "order", "bbox"}
  → recognize(region) → Block
  → build_body(blocks) → LaTeX 正文
```

```python
Block = {"order": int, "type": "text"|"formula", "content": str,
         "latex": str, "confidence": float, "bbox": (x, y, w, h)}
```

---

## 1. 代码地图（按这个顺序读）

| 顺序 | 文件 | 看什么 |
|---|---|---|
| 1 | `recog/postprocess.py` | 转义/清洗（最简单，先懂） |
| 2 | `recog/ocr_engine.py` | PaddleOCR 封装与版本兼容 |
| 3 | `recog/formula.py` | pix2tex 封装与极性 |
| 4 | `recog/engine.py` | 统一入口、分派、空 Block |
| 5 | `compose/builder.py` | `build_body` / `compose_document` |
| 6 | `compose/template.py` | 模板与 `% BODY` |
| 7 | `recog/vlm.py`（了解） | AI 模式也产出同样的 Block |

---

## 2. 核心函数走读

### 2.1 转义 vs 清洗（最容易混）

```python
def escape_latex(s):          # 文字行
    out = "".join(SPECIAL.get(ch, ch) for ch in s)
    for src, dst in UNICODE_FIXES.items():
        out = out.replace(src, dst)
    return out

def clean_latex(s):           # 公式行
    s = s.replace("\\left", "").replace("\\right", "")
    return re.sub(r"\s+", " ", s).strip()
```

- 文字是**普通文本**：`% & _ # $ { } ~ ^ \` 必须转义；
- 公式是**LaTeX 源码**：转义会破坏语法，只去 `\left/\right` 并压缩空白；
- `escape_latex` 先逐字符转义，再做 Unicode 修正（`′ ² − × ≤` 等），顺序不能反。

### 2.2 文字识别封装（`ocr_engine.py`）

- **单例**：`_ocr is None` 才初始化，模型只加载一次；
- **默认 3.x**：`TextRecognition(en_PP-OCRv5_mobile_rec)` 只做识别，
  因为 layout 已经切好行；返回 `rec_text / rec_score`；
- **3.x 完整 OCR 回退**：`predict` → `rec_texts / rec_scores`；
- **2.x 回退**：`ocr` → 嵌套 list `[box, (text, score)]`；
- 空结果安静返回 `("", 0.0)`；多段文字用**空格**拼接。

**性能坑**：默认 `PP-OCRv5_server_det + server_rec` 在 CPU 上约 50 秒/行；
mobile 识别模型约 0.7 秒/行，模型名可用 `B2T_OCR_MODEL` 覆盖。
**线程坑**：PaddleX 全局上下文必须在主线程、PyQt5 之前初始化，
否则后台线程首次创建模型会报 `PDX has already been initialized`。

### 2.3 pix2tex 封装（`formula.py`）

```python
arr = cv2.cvtColor(img, BGR2GRAY) if img.ndim == 3 else img
if np.mean(arr) < 127:        # 字=白/背景=黑 -> 翻转
    img = cv2.bitwise_not(img)
```

- layout 给的是“字=白、底=黑”；pix2tex 要“白底黑字”；
- 模型不输出置信度，给经验值 **0.8**；
- 真正质量兜底靠花括号配对 + 人工校对。

### 2.4 统一入口（`engine.py`）

```python
def recognize(region):
    img = region["image"]
    if img is None or img.shape[1] < 20:
        return _empty_block(region)
    engine_img = _to_engine_image(img)     # 2D→BGR + 极性翻转
    if region["type"] == "formula":
        content, conf = recognize_formula(engine_img)
        latex = clean_latex(content)
    else:
        content, conf = recognize_text(engine_img)
        latex = escape_latex(content)
    return {..., "order": region["order"], "bbox": region["bbox"]}
```

要讲清：窄行过滤、空 Block 字段齐全、`order/bbox` 原样透传。

### 2.5 合成（`compose/builder.py`）

`build_body` 规则：

1. 按 `order` 排序（**不依赖列表原顺序**）；
2. 公式行：先把文字缓冲收尾，再追加 `$$ ... $$`；
3. 文字行：
   - 上一行以 `.:;!?` 结尾，或本行以大写字母开头 → **另起一段**；
   - 否则视为续行，用空格合并；
4. 空 `latex` 跳过，避免 `$$ $$`。

`compose_document`：`blocks = [recognize(r) for r in regions]` → `build_body` → 套模板。

**多图/结构操作**（知道用途即可）：`merge_documents`（每张 `\newpage`）、
`append_documents`、`reorder_pages`、`move_block`、`merge_row`、
`merge_page`、`split_page_at`。

---

## 3. 要能回答

1. **`escape_latex` 和 `clean_latex` 能混用吗？** 不能，文字转义、公式清洗。
2. **为什么识别前要翻转极性？** 引擎按“白底黑字”训练。
3. **为什么本地文字识别快？** 只跑 mobile 识别、不跑检测，单行约 0.7 秒。
4. **PaddleOCR 3.x/2.x 怎么兼容？** 优先 `TextRecognition`；旧版再回退完整 OCR。
5. **空图为什么曾崩？** “空结果”被误判成版本问题，回退 `.ocr(cls=False)`。
6. **段落怎么合并？** 标点结尾/大写开头另起段，否则续行。
7. **公式为什么去 `\left/\right`？** pix2tex 常给不配套的尺寸命令。
8. **多图怎么分页？** 每张之间 `\newpage`，Block 连续重编号。
9. **AI 模式和本地模式怎么共用代码？** 都产出 Block，后面完全一样。

---

## 4. 三个必须现场讲的函数

| 函数 | 一句话 |
|---|---|
| `engine.recognize` | “看 type 分派；进引擎前翻成白底黑字；窄行直接空 Block。” |
| `postprocess.escape_latex` | “逐字符转义 LaTeX 特殊符号，再修正 OCR 常见 Unicode。” |
| `builder.build_body` | “按 order 排序，公式包 `$$`，续行合并、标题分段、空行跳过。” |

---

## 5. 接口边界

- **上游 B**：只消费 `Region`；`type` 不可信时也要兜底（空 Block）。
- **下游 D**：只认 `Block`；`latex` 必须可直接进 `build_body`。

---

## 6. 现场验证

```powershell
python -m recog.engine assets/test_text.png
python -m compose.builder
python -m pytest -q -k "recognize or build_body or merge"
```

---

## 7. 60 秒自检

- [ ] 能说出转义和清洗的区别；
- [ ] 能解释 3.x 空结果 bug；
- [ ] 能背出 `build_body` 的分段规则；
- [ ] 能说出 `order` 为什么必须排序；
- [ ] 能解释 AI 模式为什么不经过 `recognize` 但结果一致。
