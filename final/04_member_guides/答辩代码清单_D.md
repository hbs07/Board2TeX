# 答辩代码清单 · D（李若宸 · 应用与评估）

> 你负责：编辑/校对、行页合并与撤销、笔记库、评估指标。
> 答辩目标：能解释「识别结果怎么变成用户满意的文档」「怎么量化效果」。

---

## 0. 先懂这些（所有人共用）

```
C 的 Document {"blocks", "tex_source"}
  → 编辑区渲染（一行一个输入框）
  → 改动写回 block["latex"]
  → _rebuild_tex() 重建正文 → 预览 / 导出
```

```python
Block = {"order": int, "type": "text"|"formula", "content": str,
         "latex": str, "confidence": float, "bbox": (x, y, w, h)}
```

---

## 1. 你必懂的代码

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `gui/main_window.py`（编辑区） | `show_blocks` / `_on_block_edited` / `_move_block` / `_merge_row` / `_merge_page` / `_split_page` / `_undo` | 一行一个输入框、改动写回、页大小变化、撤销栈 |
| `gui/main_window.py`（导出） | `on_export_tex` / `on_export_pdf` / `_rebuild_tex` | 导出前必须重建 tex |
| `vault/db.py` | `init_db` / `create_note` / `append_to_note` / `get_note` / `delete_note` | 表结构、追加分隔符、更新时间 |
| `gui/notes_dialog.py` | `NotesDialog` | 新建/预览/删除笔记 |
| `eval/metrics.py` | `cer` / `formula_exact` / `usable_rate` | 编辑距离、公式归一化、人工可用率 |
| `eval/run_eval.py` | `evaluate_board` / `summarize` / `write_report` | 自动指标怎么算、报告怎么生成 |

### 不需要逐行讲

- 图像增强/切行（B 主讲）；
- 识别引擎内部（C 主讲）。

---

## 2. 要能回答

1. **编辑后为什么导出的是新内容？**
   输入框 `textChanged` → 写回 `block["latex"]`；导出前 `_rebuild_tex()` 用 blocks 重建正文。
2. **行合并怎么影响分页？**
   合并行只在源页少一行；跨页时目标页行数不变，源页 -1，空页自动清理。
3. **页合并怎么实现？**
   两页大小相加、去掉 `\newpage`，页标签合并显示。
4. **任意分页怎么实现？**
   `split_page_at`：在某行处把所在页大小一分为二；页首行不能分页。
5. **撤销为什么会在改文字后失效？**
   快照包含整份 blocks；打字后再恢复会丢改动，所以编辑/移动/排序后清空撤销栈。
6. **笔记怎么存？**
   `notes(id,title,body,created_at,updated_at)`；body 只存正文，追加时用 `\newpage` 连接。
7. **评估口径？**
   合成板书：行数/分类/CER/公式匹配；实拍：人工记录改动次数算可用率。两者不能混着报。

---

## 3. 三个必须现场讲的函数

| 函数 | 一句话讲法 |
|---|---|
| `db.append_to_note` | “把本次正文追加到笔记末尾，用 `\newpage` 分隔，并刷新更新时间。” |
| `MainWindow._on_block_edited` | “输入框一改就写回 block，重建 tex，并触发防抖预览。” |
| `metrics.cer` | “编辑距离 ÷ 参考长度；越低越好，空格差异先归一化。” |

---

## 4. 与 C / A 的接口

- 你消费 C 的 `Block`；改的是 `latex` 字段，不动结构；
- 预览/编译由 A 的 `preview` / `exporter` 提供，你只负责“什么时候调用”。

---

## 5. 验证命令

```powershell
python -m pytest -q -k notes
python tools/make_eval_assets.py
python -m eval.run_eval
```

评估报告在 `data/eval/report.md`；快照在 `docs/03-report/Board2TeX_评估报告.md`。

---

## 6. 可能追问

- **为什么用 SQLite？** 单机、零配置、Python 标准库自带；笔记量级不需要服务端。
- **CER 以外还看什么？** 行数是否正确、分类是否正确、公式完全匹配率；单看 CER 会掩盖切分问题。
- **低置信度标红规则？** 文字看置信度（<0.85）；公式看空结果/括号不配对（pix2tex 不给真实置信度）。
