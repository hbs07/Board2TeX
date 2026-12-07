# Board2TeX

> **板书照片 → 可编译 LaTeX → PDF** · ICSP Track A · Fall 2026 · 团队项目

拍一张（或一组）板书照片，自动完成 **图像增强 → 按行切分 → 识别 → 合成 .tex → 渲染 PDF**，
并提供逐行校对、实时预览、行/页合并、笔记归档与效果评估。

![界面预览](docs/images/ui.png)

## 功能

- **导入**：支持多选、追加导入、按页调整顺序；自动按文件名自然排序。
- **识别（两条链路）**
  - 本地离线：PaddleOCR mobile（文字）+ pix2tex（公式），适合印刷体/工整板书；
  - AI 模式：预处理后调用视觉大模型（OpenAI 兼容接口），适合手写、双栏、真实照片。
  - 工具栏 **Engine** 可选 **Auto / Local / AI**；`Recognize` 按所选引擎执行：
    Auto 有 API 用 AI、否则本地，Local 强制离线，AI 强制走视觉模型。
  - 本地识别在**后台线程**运行，模型加载期间界面不会“未响应”；
    首次加载文字 mobile 模型约 8 MB，公式 pix2tex 冷启动可能约 1 分钟，之后单行约 0.7 秒。
- **校对吧**：一行一个输入框；低置信度/公式括号异常标红；改动实时写回。
- **排版调整**：行上移/下移、删除整行、两行合并、两页合并、任意行前分页、撤销（合并/分页/删除）。
- **实时预览**：当前 tex 后台编译成 PDF 并逐页渲染，改完约 1 秒更新。
- **导出**：`.tex` 与 PDF；导出前自动用编辑后的内容重建正文。
- **笔记**：可新建多份笔记，把当前内容**追加**到任意笔记；支持预览、删除。
- **评估**：CER、公式完全匹配、人工可用率，自动生成报告。

## 架构

```
板书照片
   │
   ▼
preprocess/   读图、缩放、CLAHE、Otsu、裁剪          (A + B)
   │  pre = {"binary", "bgr"}
   ▼
layout/       极性统一、投影切行、行分类、碎片合并    (B)
   │  regions = [Region, ...]
   ▼
recog/        文字 → PaddleOCR；公式 → pix2tex        (C)
   │          或：整图 → 视觉大模型（AI 模式）
   ▼
compose/      按 order 拼装、段落合并、分页            (C)
   │  doc = {"blocks", "tex_source"}
   ▼
gui/          校对编辑、实时预览、导出 PDF             (A + D)
vault/        笔记库（SQLite，可新建/追加）            (D)
eval/         指标与评估报告                           (D)
```

三个冻结结构（模块之间只认它们）：

```python
Region   = {"bbox": (x, y, w, h), "type": "text"|"formula",
            "order": int, "image": ndarray, "confidence": float}

Block    = {"order": int, "type": str, "content": str,
            "latex": str, "confidence": float, "bbox": (x, y, w, h)}

Document = {"blocks": [Block, ...], "tex_source": str}
```

一条龙入口：

```python
from main import pipeline
pre, regions, doc = pipeline("board_photo.jpg")   # doc["tex_source"] 可直接编译
```

## 快速开始

环境安装（Windows + uv + Python 3.12）见
**[docs/05-setup/环境安装指南.md](docs/05-setup/环境安装指南.md)**。装好依赖后：

```powershell
# 激活虚拟环境（路径以环境指南为准）
.venv_b2t\Scripts\Activate.ps1

python -m gui.main_window                          # 图形界面
python main.py example/test_local.png data/exports # 推荐本地测试图
python main.py assets/test_text.png data/exports   # 其它样例
python -m pytest -q                                # 快速测试（不加载模型）
```

依赖：`requirements.txt`；导出 PDF 需要 **xelatex**（TeX Live / MiKTeX），
预览还需要 **pdftoppm**（TeX Live 自带）。

## 使用

### 图形界面

> 界面文案以英文为主，工具提示/说明中附中文。

1. **Import**：可多选；导入后自动识别。识别前先在工具栏 **Engine** 选择
   Auto（默认）/ Local / AI；Auto 在未配置 API 时自动用本地链路。
2. 在右侧逐行校对；`↑` / `↓` 调顺序，`M`（Merge）与上一行合并，
   `P`（Page）在当前位置分页，`×` 删除整行（可撤销）。
3. 页标题栏的 **Merge into previous** 可去掉分页符；工具栏 **Undo** 可回退合并/分页/删除。
4. 右侧预览实时更新；点 **Expand** 可看整页大图。
5. **Export .tex / Export PDF**。
6. **Save to Note**：选择已有笔记或新建，把当前正文追加进去；**Notes** 窗口可预览/删除。

### AI 识别配置

学校 API key 可在 <https://hpc.westlake.edu.cn/#/ai-campus> 获取。
AI 测试图：`example/test_ai1.jpg`、`example/test_ai2.jpg`。

配置二选一（**不要把密钥提交进仓库**）：

1. 环境变量：

```powershell
$env:B2T_VLM_BASE_URL = "https://hpc-api.westlake.edu.cn/v1"
$env:B2T_VLM_API_KEY  = "你的密钥"
$env:B2T_VLM_MODEL    = "Qwen"        # 需支持 image 输入
```

2. 仓库根目录 `vlm.local.json`（已 gitignore）：

```json
{ "base_url": "https://hpc-api.westlake.edu.cn/v1", "api_key": "...", "model": "Qwen" }
```

使用 AI 模式会把预处理后的板书图上传到所配置的接口；识别结果仍可逐行修改。
AI 需要上传图片并等待模型推理（手写双栏实测 11 行约 10 秒）；本地模型预热后
通常更快。印刷体、无网络或演示现场优先选 **Local**，但**第一次**本地公式模型
冷启动可能较慢，建议提前跑一次或在演示前预热。

本地文字模型可用环境变量 `B2T_OCR_MODEL` 覆盖，默认
`en_PP-OCRv5_mobile_rec`；中文板书可改 `PP-OCRv5_mobile_rec`。

### 命令行

```powershell
python main.py assets/test_text.png data/exports   # 本地识别 + 编译
```

## 项目结构

```
main.py                 # pipeline() 与命令行入口
config.py               # MAX_SIDE 等全局常量
preprocess/             # 图像入口与增强（四步）
layout/                 # 切行、行分类、可视化
recog/                  # PaddleOCR / pix2tex / 转义清洗 / 统一入口 / 视觉大模型
compose/                # 模板与 Block → LaTeX（合并、分页、重排）
gui/                    # 主窗口、实时预览、导出、笔记窗口、主题
vault/                  # SQLite 笔记库
eval/                   # 指标、数据集读取、评估入口
assets/                 # 示例图片与图标（含 eval 合成集）
tests/                  # 契约测试 + 验收测试 + 指标/解析单测
tools/                  # 环境检查、样例生成、打包、图标
docs/                   # 提案、分工、报告、AI 指南、环境指南
final/                  # 期末提交材料（报告/代码/演示/个人清单）
```

## 测试

```powershell
python -m pytest -q            # 快速套件：46 passed（不加载模型，约 20s）
python -m pytest -q -m slow    # 完整套件：额外 2 条真模型端到端
```

- `tests/test_contracts.py`：冻结接口的结构守卫（字段/类型/顺序）；
- `tests/test_acceptance.py`：验收标准（切行、分类、合成、识别、笔记、编译、GUI）；
- `tests/test_eval_metrics.py`：CER / 公式归一化 / 可用率；
- `tests/test_vlm_parse.py`：视觉模型 JSON 解析（不联网）。

另外 `python tools/check_code_ownership.py` 会检查**每个 `.py` 都有主讲与互审**，
`tests/test_code_ownership.py` 已把它纳入测试。

## 评估

```powershell
python tools/make_eval_assets.py     # 生成合成板书 + 逐行真值（只需一次）
python -m eval.run_eval              # 自动指标 → data/eval/report.md
python -m eval.run_eval --mode manual  # 实拍可用率（按 eval/labels.csv）
```

当前合成集（4 张 / 15 行）：**行数 100% · 分类 100% · 文字 CER 0.0% · 公式完全匹配 50%（相似度约 70%）**。
合成集不代表手机实拍；实拍需按人工可用率口径单独统计。详见
[docs/03-report/Board2TeX_评估报告.md](docs/03-report/Board2TeX_评估报告.md)。

### 改进方向

- **自动屏幕检测与透视矫正**：当前本地链路假设拍摄端正；投影幕布照片里
  有墙、人、桌子、倾斜和反光时，先自动检测屏幕四边形并做透视矫正，
  再交给 layout/OCR。这是最优先的实拍改进方向。
- **行内公式混排**：当前按整行判 `text/formula`，像 F1–F5 这种
  “英文句子 + 行内数学”无法还原；计划让 VLM 直接输出整行 LaTeX
  （保留 `$...$`），或增加行内公式切分。
- 双栏自动切分、手写识别、中文板书、反光处理。

## 文档导航

- 提案与分工：[docs/01-proposal/](docs/01-proposal/)、[docs/02-roles/](docs/02-roles/)
- 期中材料（归档）：[docs/03-report/midterm/](docs/03-report/midterm/)
- 问题与改进记录：[docs/03-report/Board2TeX_问题与改进记录.md](docs/03-report/Board2TeX_问题与改进记录.md)
- 答辩代码清单（索引，详细版在 `docs/03-report/member-guides/`）：[docs/03-report/Board2TeX_答辩代码清单.md](docs/03-report/Board2TeX_答辩代码清单.md)
- 评估报告：[docs/03-report/Board2TeX_评估报告.md](docs/03-report/Board2TeX_评估报告.md)
- AI 辅导指南：[docs/04-ai-guides/](docs/04-ai-guides/)
- 环境安装：[docs/05-setup/环境安装指南.md](docs/05-setup/环境安装指南.md)
- **期末提交材料（报告/代码/演示/个人清单）：[final/](final/)**
- 代码归属与互审表：[docs/03-report/member-guides/代码归属与互审表.md](docs/03-report/member-guides/代码归属与互审表.md)
- 协作规范：[.github/pull_request_template.md](.github/pull_request_template.md)

## 团队

| 成员 | 职责 |
|---|---|
| 胡秉善（A，组长） | 图像入口、集成、GUI 框架、PDF 编译、项目管理 |
| 郭佳欣（B） | 图像增强、版面分析（切行/分类/可视化） |
| 陶谱州（C） | 识别引擎接入（PaddleOCR / pix2tex）、LaTeX 合成 |
| 李若宸（D） | GUI 控件、校对编辑、导出、笔记库、评估 |

协作方式：`main` 受保护，成员走 `feature/xxx` 分支 + PR；commit 格式 `模块: 做了什么`。

## 诚信声明（AI 辅助与开源组件）

本项目按课程要求声明 AI 辅助范围：

- **AI 辅助的部分**：项目骨架代码（函数签名、类型注解、文档字符串与占位实现）由 AI 生成，经组长审查后发放；`gui/main_window.py` 大部分实现由 AI 生成（布局、控件接线、状态切换、后台 worker/信号），组长提出行为需求、审查修改并接入真实流水线；`preprocess/pipeline.py`、`main.py`、`gui/exporter.py` 等集成代码由 AI 起草框架、经组长补全并逐行验证；文档、演示文稿与讲稿由 AI 协助起草。
- **成员独立完成的部分**：各模块算法实现（图像增强、切行、分类、识别封装、LaTeX 拼接、笔记库、评估）、GUI 行为定义与笔记/对话框集成、联调调试、测试用例与全部技术决策。
- **开源组件**：文字识别使用 PaddleOCR，公式识别使用 pix2tex；均为开源模型，将在项目报告中注明。

AI 辅助范围以本声明为准；细节以项目报告中的 AI 辅助说明章节为准。
