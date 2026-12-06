# 答辩代码清单 · B（郭佳欣 · 图像增强与版面）

> 你负责：图像增强四步、切行、行分类、可视化。
> 答辩目标：能解释**一张照片怎么变成一行行 Region**，以及每个参数为什么这么定。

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

## 1. 代码地图（按这个顺序读）

| 顺序 | 文件 | 看什么 |
|---|---|---|
| 1 | `preprocess/enhance.py` | 四个函数，逐个弄懂输入/输出 |
| 2 | `layout/segment.py` | 极性、切行、碎片合并、Region 组装 |
| 3 | `layout/classify.py` | 四个特征与阈值 |
| 4 | `layout/visualize.py` | 画框验证 |
| 5 | `layout/pipeline.py` | 对外只暴露 `analyze_layout` |

---

## 2. 核心算法走读

### 2.1 增强四步（`preprocess/enhance.py`）

| 函数 | 做法 | 关键点 |
|---|---|---|
| `to_gray` | `cv2.cvtColor(bgr, BGR2GRAY)` | 三通道 → 单通道，后续才能做阈值 |
| `normalize` | `createCLAHE(2.0, (8,8)).apply` | 局部对比度，解决拍照明暗不均 |
| `binarize` | `threshold(..., THRESH_BINARY+OTSU)` | 自动阈值，输出只有 0/255 |
| `crop_content` | `fg = bin_img < 128`，取行列投影包围盒 | 裁掉四周空白；空图原样返回 |

**为什么极性不在这层统一**：enhance 只管“黑白”，`layout` 入口的
`ensure_foreground_white` 统一成“字=白”，避免两个模块各翻一次。

### 2.2 切行（`layout/segment.py`）

```python
def ensure_foreground_white(bin_img):
    if np.mean(bin_img) > 127:      # 整体偏白 = 黑字白底
        return cv2.bitwise_not(bin_img)
    return bin_img
```

```python
row_proj = (bin_img > 0).sum(axis=1)
# 0 → 有字：一行开始；有字 → 0：一行结束
# 高度 < min_h(默认 16) 当噪声丢掉
```

**碎片合并 `_merge_fragments`**：

- 现象：`\sum_{k}` 的 k 与 Σ 之间有一行空白，被切成独立 Region；
- 条件：与上一段间隙 ≤ `max(6, 0.4×上一段高度)` **且** 本段高度 ≤ `0.6×上一段高度`；
- 结果：并回上一行，避免 order 错位。

**行高阈值**：默认 16px 是兼顾板书与打印文档；固定 28px 会把缩放后的
PDF/文档正文整行丢掉（实测 20px 行高全部消失）。

### 2.3 组装 Region（`analyze_layout`）

1. 统一极性；
2. 逐行切分；
3. 每行用**列投影**去掉左右空白，得到 `block`；
4. `classify_line(block)` 判文字/公式；
5. 按 `bbox.y` 排序，`order = 0,1,2...`。

### 2.4 行分类（`layout/classify.py`）

记分（总分 ≥3 判 formula）：

| 特征 | 条件 | 分 |
|---|---|---|
| 墨迹稀疏 | `density < 0.185` 且 `h/w ≥ 0.12` | +2 |
| 行紧凑且够宽 | `w > 250` 且 `h/w > 0.20` | +1 |
| 字高差异大 | `std(heights) > 0.50 × mean` | +1 |
| 面积离群 | `max(area) > 2.5 × median` | +1 |

**为什么不用单一高宽比**：`Limits` 这种短标题也很“紧凑”，会被误判成公式；
加入墨迹占比后，15 行标注样例达到 15/15。

### 2.5 可视化（`draw_regions`）

- 绿色 = text，红色 = formula；
- 左上角写 `order:type`；
- 产物 `data/layout_check/annotated.png`。

---

## 3. 要能回答

1. **为什么切行前要统一“字=白”？**
   投影统计 `>0` 的像素；统一极性后全模块只处理一种约定。
2. **`split_lines` 怎么判断行首/行尾？**
   行前景数 0→>0 是开始，>0→0 是结束；高度不足 `min_h` 丢弃。
3. **上下标被切开怎么办？**
   `_merge_fragments` 按“间隙小 + 高度远小于上一行”并回去。
4. **Otsu 做了什么？**
   自动找使前景/背景类间方差最大的阈值，不用手调。
5. **CLAHE 的 `clipLimit=2.0` 为什么？**
   太大放大噪声，2.0 在样例上对比度够且不炸。
6. **双栏/手写为什么切不出来？**
   行间没有完整空白、整宽投影永远有墨迹；改用 AI 识别。
7. **切行多了/少了怎么排查？**
   先看 `annotated.png`；多了调大 `min_h`，少了看是否粘连（调小或加行内切分）。
8. **分类错了怎么办？**
   置信度标红，用户在编辑区改；分类只是加速，不是最终裁决。

---

## 4. 三个必须现场讲的函数

| 函数 | 一句话 |
|---|---|
| `segment.split_lines` | “按行统计前景像素，0→有字是行首、有字→0 是行尾，太矮当噪声。” |
| `classify.classify_line` | “墨迹稀疏 + 行紧凑 + 字高差异 + 面积离群，四项打分 ≥3 判公式。” |
| `segment.ensure_foreground_white` | “整体偏白就取反，保证全模块都是字=白。” |

---

## 5. 与 C 的接口

C 只消费你的 `Region`：

- `type` 决定 OCR 还是 pix2tex；
- `image` 是裁剪好的一行；
- `order` 决定文档顺序。

**强调**：你只保证 Region 结构正确，不关心 C 用什么引擎。

---

## 6. 现场验证

```powershell
python -m preprocess.enhance assets/test_text.png data/enhance_check
python -m layout.pipeline assets/test_text.png data/layout_check
python -m pytest -q -k "layout or binary"
```

看 `annotated.png`：5 个框，2 红（公式）3 绿（文字）。

---

## 7. 60 秒自检

- [ ] 能画出“灰度 → CLAHE → Otsu → 裁剪”的流程；
- [ ] 能解释 `ensure_foreground_white` 的判断条件；
- [ ] 能说出 `_merge_fragments` 的两个条件；
- [ ] 能背出分类的四个特征与阈值；
- [ ] 能解释为什么双栏/手写需要 AI。
