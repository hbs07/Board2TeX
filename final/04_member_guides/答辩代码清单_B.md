# 答辩代码清单 · B（郭佳欣 · 图像增强与版面）

> 你负责：图像增强四步、切行、行分类、可视化。
> 答辩目标：能解释「一张照片怎么变成一行行 Region」，以及每个参数为什么这么定。

---

## 0. 先懂这些（所有人共用）

```
照片 → load_image/preprocess → pre["binary"]（二值图）
     → analyze_layout(binary) → regions = [Region, ...] → 交给 C
```

```python
Region = {"bbox": (x, y, w, h), "type": "text"|"formula",
          "order": int, "image": ndarray, "confidence": float}
```

约定：**字=白（255）、背景=黑**；`order` 从 0 连续递增。

---

## 1. 你必懂的代码

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `preprocess/enhance.py` | `to_gray` / `normalize` / `binarize` / `crop_content` | 每一步输入输出、CLAHE 参数、Otsu、投影裁剪 |
| `layout/segment.py` | `ensure_foreground_white` / `split_lines` / `_merge_fragments` / `analyze_layout` | 极性统一、水平投影切行、碎片合并、Region 组装 |
| `layout/classify.py` | `classify_line` | 四个特征与阈值、为什么用墨迹占比、15/15 调参 |
| `layout/visualize.py` | `draw_regions` | 红/绿框、编号位置 |
| `layout/pipeline.py` | 转口 + 自测脚本 | 为什么 layout 只暴露 `analyze_layout` |

### 不需要逐行讲

- GUI 与编译（A/D 主讲）；
- 识别引擎内部（C 主讲）。

---

## 2. 要能回答

1. **为什么切行前要把图变成“字=白”？**
   投影统计 `>0` 的像素；统一极性后全模块只处理一种约定，不会反色出错。
2. **`split_lines` 怎么判断一行开始/结束？**
   行前景像素数从 0 变 >0 是开始，从 >0 变 0 是结束；高度 < `min_h` 当噪声丢掉。
3. **上下标被切开怎么办？**
   `_merge_fragments`：间隙 ≤ 上一行高度 40%、且本段高度 ≤ 上一行 60% 时并回上一行
   （典型：`\sum_{k}` 的 k 被单独切出来）。
4. **为什么不用“高宽比”一个特征分类？**
   短文本行（如 `Limits`）也很紧凑；加入墨迹占比、字高差异、面积离群后 15 行全对。
5. **Otsu 做了什么？**
   自动找使前景/背景类间方差最大的阈值，不需要手动调数字。
6. **双栏/手写为什么切不出来？**
   行与行之间没有完整空白、整宽投影永远有墨迹；这是版面能力边界，改用 AI 识别。

---

## 3. 三个必须现场讲的函数

| 函数 | 一句话讲法 |
|---|---|
| `segment.split_lines` | “按行统计前景像素，0→有字是行首、有字→0 是行尾，太矮的当噪声。” |
| `classify.classify_line` | “墨迹稀疏 + 行紧凑 + 字高差异 + 面积离群，四项打分 ≥3 判公式。” |
| `segment.ensure_foreground_white` | “整体偏白就取反，保证全模块都是字=白。” |

---

## 4. 与 C 的接口

C 只消费你的 `Region`：

- `type` 决定走 OCR 还是 pix2tex；
- `image` 是裁剪好的一行图；
- `order` 决定最终文档顺序。

**答辩时强调**：你只保证 Region 结构正确，不关心 C 用什么引擎。

---

## 5. 验证命令

```powershell
python -m preprocess.enhance assets/test_text.png data/enhance_check
python -m layout.pipeline assets/test_text.png data/layout_check
python -m pytest -q -k "layout or binary"
```

看 `data/layout_check/annotated.png`：5 个框，2 个红框（公式）、3 个绿框。

---

## 6. 可能追问

- **CLAHE 的 clipLimit 为什么 2.0？** 过大放大噪声；2.0 在样例上对比度足够且不炸。
- **`min_h=28` 怎么来的？** 小于一行的最低字高；过小会保留噪点，过大会漏小字。
- **分类错了怎么办？** 置信度标红，用户可在编辑区改；分类只是加速，不是最终裁决。
