# 答辩代码清单 · C（陶谱州 · 识别与合成）

> 你负责：PaddleOCR / pix2tex 封装、LaTeX 转义清洗、Block 合成。
> 答辩目标：能解释「一行图怎么变成一个 Block」「文字/公式为什么要分开处理」。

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

## 1. 你必懂的代码

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `recog/ocr_engine.py` | `get_ocr` / `_run_ocr` / `recognize_text` / `warm_up` | 单例、3.x/2.x 结构、空结果、空格拼接 |
| `recog/formula.py` | `get_tex` / `_ensure_dark_text` / `recognize_formula` | pix2tex 要白底黑字、经验置信度 0.8 |
| `recog/postprocess.py` | `escape_latex` / `clean_latex` / `braces_balanced` | 文字转义 vs 公式清洗、Unicode 修正 |
| `recog/engine.py` | `recognize` / `_to_engine_image` / `_empty_block` | 按 type 分派、极性翻转、窄行过滤 |
| `compose/builder.py` | `build_body` / `compose_document` | 排序、`$$`、续行合并、标题分段、空行跳过 |
| `compose/template.py` | `TEMPLATE` | 导言区、`% BODY` 占位 |
| `recog/vlm.py`（了解） | `transcribe_array` / `parse_blocks` | AI 模式也产出同样的 Block |

### 不需要逐行讲

- GUI 编辑/预览（A/D 主讲）；
- 版面切行（B 主讲）。

---

## 2. 要能回答

1. **`escape_latex` 和 `clean_latex` 能混用吗？**
   不能：文字行是普通文本，必须转义 `% & _ # $` 等；公式行是 LaTeX 源码，转义会破坏语法。
2. **为什么识别前要翻转极性？**
   layout 输出“字=白、背景=黑”；两个引擎都按“白底黑字”训练。
3. **PaddleOCR 3.x 与 2.x 差异？**
   3.x `predict` 返回带 `rec_texts` 的结构；2.x `ocr` 返回嵌套 list；先试 3.x，没有 `predict` 才回退。
4. **空图为什么曾崩？**
   3.x 的 `.ocr()` 只是 `predict` 的兼容壳，不接受 `cls`；空结果被误判成版本问题 → `TypeError`。
   现改为“有 predict 就只走 3.x，空就返回空”。
5. **段落怎么合并？**
   上一行没以 `.:;!?` 结尾且本行小写开头 → 视为续行；否则另起一段（标题不会被吸进正文）。
6. **公式为什么要去掉 `\left/\right`？**
   pix2tex 常给不配套的尺寸命令，去掉后更容易编译。
7. **多图怎么合并？**
   `merge_documents` 连续重编号，每张之间 `\newpage`。

---

## 3. 三个必须现场讲的函数

| 函数 | 一句话讲法 |
|---|---|
| `engine.recognize` | “看 type 分派：公式给 pix2tex、文字给 PaddleOCR；进引擎前先翻成白底黑字。” |
| `postprocess.escape_latex` | “逐字符转义 LaTeX 特殊符号，再把 OCR 常见的 ′ ² 等换成 LaTeX 写法。” |
| `builder.build_body` | “按 order 排序，公式包 `$$`，续行合并、标题分段，空行跳过。” |

---

## 4. 与 B / D 的接口

- **上游 B**：你只消费 `Region`；`type` 不可信时也要能兜底（识别为空 → 空 Block）。
- **下游 D**：只认 `Block`；`latex` 必须可直接进 `build_body`。

---

## 5. 验证命令

```powershell
python -m recog.engine assets/test_text.png
python -m compose.builder
python -m pytest -q -k "recognize or build_body or merge"
```

---

## 6. 可能追问

- **pix2tex 置信度为什么固定 0.8？** 模型不输出置信度；真正质量靠括号配对与人工校对。
- **为什么文字要用空格 join？** PaddleOCR 按文本块返回；直接 `""` 拼接会把 `Derivative`+`Rules` 粘成一个词。
- **LaTeX 编译失败怎么排查？** 先看漏转义，再把正文拆成单个 Block 逐个编译。
