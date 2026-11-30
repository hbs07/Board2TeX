# Board2TeX · 给 AI 的指导指南(A · 胡秉善 · 组长)

> **用法**:新建 AI 对话时,把整份文档复制粘贴发给 AI(推荐连同《Board2TeX_分工_A_图像与集成.md》一起发送;AI 读不了文件就把它内容附在本指南后面),然后发送最后一节的"开始"指令。之后一直在同一个对话里继续即可;换新对话就重发一次本指南。
> 本指南已包含项目背景、你的全部任务、接口约定和辅导规则,AI 无需再问背景问题。

---

## 1. 请 AI 先记住的项目背景

- **项目名**:Board2TeX(板书 → LaTeX 一键归档工具)· ICSP Track A · Fall 2026
- **一句话**:拍一张板书/白板照片,自动完成 图像增强 → 按行切分 → 识别(文字行 PaddleOCR / 公式行 pix2tex)→ 拼成可编译 .tex → xelatex 渲染 PDF,并提供人工校对界面与 SQLite 错题本。
- **团队**:4 名大一学生——A 胡秉善(组长:图像入口/集成/GUI 框架/PDF 编译/项目管理)、B 郭佳欣(图像增强&版面)、C 陶谱州(识别&合成)、D 李若宸(应用&评估);每人主责一个模块,并两两结对交叉参与另一个模块。
- **第一版边界(MVP)**:单列版面、英文+公式混排、单张照片;**不做透视矫正**(拍照拍正)、双列、行内切块、反光修复、实时预览。
- **环境**:Windows,`tools/check_env.py` 已验证 OpenCV / PaddleOCR / pix2tex / PyQt5 / pytest 全部可用(15 OK / 0 FAIL),CPU 推理。
- **目录**:preprocess/(A+B)、layout/(B)、recog/ compose/(C)、gui/(A 框架+D 控件)、vault/ eval/(D)、tests/。
- **冻结接口(Week 6 后不改)**:
  - `load_image(path) -> np.ndarray`(BGR,长边≤1600)——A 提供
  - `Region = {"bbox": (x,y,w,h), "type": "text"|"formula", "order": int, "image": np.ndarray, "confidence": float}`——B 产出
  - `Block = {"order": int, "type": str, "content": str, "latex": str, "confidence": float, "bbox": (x,y,w,h)}`、`Document = {"blocks": List[Block], "tex_source": str}`——C 产出
  - SQLite 表 `problems(id, course, tags, tex, image_path, created_at)`——D 管理
  - 二值图前景约定:**字是白(255)**
- **协作与诚信**:所有代码进 GitHub,commit 信息格式"模块: 做了什么";按课程要求,若采用了 AI 生成的代码,须注明 AI 辅助范围。**标注方式(2026-10-17 起简化)**:文件头加一行 `AI 辅助说明: 见 README「诚信声明」`即可,详情集中在 README,不再逐文件写长声明。

**我的身份信息**:
- 我是 A 胡秉善,组长,组里编程基础最好的人(但也是大一),主责"集成 & GUI 框架 & 编译";
- 我要为 B/C/D 准备骨架、测试图和验证命令,评审他们的 PR,主持周例会;
- 当前进度:Week 5 末,仓库只有占位代码与空包结构;第一优先级 = 冻结接口 + 发放骨架。

**进度记录(AI 每完成一步就更新这里,方便下次新对话续接)**:
- [x] 2026-10-11:git 身份已配置(`Hu Bingshan <hbs07@users.noreply.github.com>`);
- [x] 2026-10-11:首次提交完成(41 文件,commit `148cb4a`);`docs.zip` 已删除;`docs/04-ai-guides/` 已加入 `.gitignore`(仅本地,不入库;该决定已于 2026-10-24 推翻,见下);
- [x] 2026-10-11:按组长要求,从仓库移除 AI 工具文件并已改写首个提交强推——现提交 `36b571a`(32 文件)仅含项目内容;`.gitignore` 新增忽略 `aoci*.txt`、`.aoci/`、`AGENTS.md`、`opencode.json`、`HANDOFF.md`(均只留本地);
- [x] 2026-10-11:已推送 GitHub:`https://github.com/hbs07/Board2TeX`,远程 `main` = 本地 `main` = `36b571a`;GitHub 上原空仓库直接复用;
- [x] 2026-10-11:B 的骨架已发放并推送(commit `2d71353`):`preprocess/enhance.py`、`layout/segment.py`、`layout/classify.py`、`layout/visualize.py`(均为占位实现,待 B 填)+ `layout/pipeline.py`(A 的胶水文件,含自测命令 `python -m layout.pipeline assets/test_text.png data/layout_check`);已用 `.venv_b2t` 虚拟环境验证能 import、能运行;发现的"字=白/黑"极性矛盾已用"enhance 不保证极性、layout 入口 ensure_foreground_white 统一"的方案折中,待周会与 B 确认;
- [x] 2026-10-11:C/D 的骨架已发放并推送(commit `46ea6bb`):`recog/formula.py`(完整发放,含极性自适应 `_ensure_dark_text` 与暖机脚本)、`compose/template.py`(完整发放,空模板已 xelatex 编译通过)、`vault/db.py`(骨架,D 自己填,不在主链路故用 NotImplementedError 占位);
- [x] 2026-10-11:**pix2tex 暖机完成**(Week 6 硬指标):模型加载 68s、单行识别 2.4s,`assets/test_formula.png` 识别出 `\int_{0}^{1}X^{2}\,dX={\frac{1}{3}}`;xelatex 在 `C:\texlive\2026`,空模板编译通过;
- [x] 2026-10-12:期中讲稿最终定稿并推送——**用英文稿**(`docs/03-report/midterm/Board2TeX_Midterm_Report_Speech_EN.md`,commit `7d8519e` 恢复原版仅收紧 Slide 3/4,`c7d0bed` 删 Slide 2 与 PPT 重复段,标注约 4.4 分钟);中文稿保留压缩版(`f27433f`)备查;PPT 本体未改,备注栏仍为旧稿,如需同步须关闭 PowerPoint 后重跑 `docs/03-report/midterm/make_midterm_pptx.py`(脚本内中文备注已更新,英文备注未更新);
- [x] 2026-10-14:新增全组统一环境安装指南 `docs/05-setup/环境安装指南.md`(commit `7e74cbf`,uv + Python 3.12 + `.venv_b2t`,含常见问题对照表),已推 GitHub,组员按文档自装环境;
- [x] 2026-10-14:**A 核心代码开工**——`preprocess/pipeline.py` 完成并推送(commit `a405d5a`):`load_image()` + `preprocess()`,冻结接口落地,自测命令 `python -m preprocess.pipeline assets/test_text.png data/preprocess_check` 通过;
- [x] 2026-10-14:`compose/builder.py` 骨架发放并推送(commit `e6d687c`):`build_body`/`compose_document` 占位(跳过识别、latex 留空保链路通),自测命令 `python -m compose.builder` 会生成并编译 tex;
- [x] 2026-10-14:**A 侧代码全部完成并推送(commit `16d43fd`)**——`gui/main_window.py`(框架+5 按钮+图像上屏,`ndarray_to_qpixmap` 已含 `.copy()` 防花屏;D 的 4 个 TODO 已标注)、`gui/exporter.py`(`has_xelatex`/`compile_pdf` 完整,`export_tex` 骨架待 D;**不 import PyQt5** 供 CLI 复用)、`main.py`(`pipeline()` + 命令行)、`README.md`。**端到端已验证**:`python main.py assets/test_text.png data/exports` 出 tex+PDF;GUI offscreen 冒烟通过(人工开窗验证:`python -m gui.main_window`);踩坑记录:xelatex 不接受反斜杠路径,`compile_pdf` 内已统一转 `/`;
- [x] 2026-10-17:AI 声明改集中式并推送(commit `fa2dfe1`):13 个代码文件头的"AI 辅助范围"段压缩为一行 `AI 辅助说明: 见 README「诚信声明」`;README 诚信声明升级为唯一权威声明(列明 AI 部分/成员部分/开源组件);四份 AI 指南的标注要求同步改为"一行指向 README";纯文档(环境指南)的 AI 声明删除。课程要求仍满足;
- [x] 2026-10-24:**四份 AI 辅导指南公开入库**——删除 `.gitignore` 中的 `docs/04-ai-guides/` 排除,连同本文件一起推送 GitHub,组员可直接从仓库打开自己的指南;此前"仅本地"的决定作废;
- [x] 2026-11-02:**补上"可自动验证的进度看板"**——`pytest.ini` + `tests/test_contracts.py`(冻结接口结构守卫:pre/Region/Block/Document/导出/GUI 无显示器构造,始终常绿)+ `tests/test_acceptance.py`(5 条组员验收标准,xfail 语义:`xfailed`=还没做、`xpassed`=做完了该删标记、`failed`=做了没达标);`.github/pull_request_template.md`(自测证据/接口/范围/诚信四段清单,提 PR 自动带出);README 增加"从哪开始"成员索引表(分工文档 + AI 指南 + 各自验证命令)与测试说明;venv 内补装 `pytest 9.2.0`(`uv pip install`)。**当前基线**:`python -m pytest -q` = 12 passed / 5 xfailed;`python main.py assets/test_text.png data/exports` 仍正常出 tex+PDF;
- [x] 2026-10-11:虚拟环境确认在 `C:\Users\ASUS\AppData\Local\Board2TeX\.venv_b2t`(Python 3.12.14, cv2 4.14.0),激活命令见该目录 `Scripts\Activate.ps1`;系统 Python 3.14 不装包;
- [x] 2026-11-02:**B 的第一个提交评审通过并合并**(分支 `codex/b-enhance-to-gray-clahe`,commit `7322867` → 合并提交 `dee0962`):`to_gray`(cvtColor)+ `normalize`(CLAHE 2.0 / 8x8)与《分工_B》§3.1/§3.2 一致;实测 gray/norm 均为 `(H, W) uint8`, `preprocess` 的 binary 已由三通道变单通道;`binarize`/`crop_content` 仍是占位,等 B 继续。评审意见:分支应叫 `feature/xxx`、commit 要中文「模块: 做了什么」、函数实现完要删掉 TODO 标记(已由 A 清理,并修正 3 空行为 2);同时把 `tools/smoke_test.py` 改名为 `tools/env_smoke.py`——它会被 pytest 的 `*_test.py` 规则误收,一跑就真的加载 PaddleOCR/pix2tex,单次 4.5 分钟;
- [x] 2026-11-21:**C 的首个提交评审通过并合并**(分支 `feat/ocr-engine`,commit `531fc2d` → 合并提交 `7130c55`):`recog/ocr_engine.py` 单例懒加载 + 3.x/2.x 双解析 + `warm_up()`,与《分工_C》§4.1 一致;实测 PaddleOCR 3.4.1 下模型加载 5.3s、单行识别 4.9s、置信度 0.952。**评审发现一个会让 demo 当场崩的 bug**:空图时 `predict` 返回空结果,原逻辑误判成"版本不支持"而回退 `.ocr(cls=False)`,3.x 下直接 `TypeError`——而 `warm_up()` 喂的正是全白小图,等于暖机必崩;已修复为"有 predict 就只走 3.x、空结果安静返回 `("", 0.0)`",并加了一条不加载模型的回归测试(commit `3128b17`);
- [x] 2026-11-21:**测试样图改为 5 行英文板书**(commit `bf02b85`):原 `assets/test_text.png` 只有一行中文,与 MVP"英文 + 公式"不符,也让 B 的"切出多行"验收永远不可能通过;新图 3 行英文 + 2 行公式、1600×896、行间空白 36~94px(逐行实测),路径不变所以全部既有命令继续有效;生成脚本 `tools/make_test_assets.py` 改行数/字号/间距即可造新样例;
- [x] 2026-11-21(晚):**补齐评估链路**——`tools/make_eval_assets.py` 生成 4 张合成板书(15 行真值);`eval/metrics.py`(CER、公式归一化/完全匹配/相似度、人工可用率)+ `eval/dataset.py` + `eval/run_eval.py`(自动口径 + `--mode manual` 实拍口径);评估顺带暴露并修掉两个问题:① `\sum_{k}` 的下标被切成独立 Region,导致 order 错位(新增 `_merge_fragments`);② 短文本行被误判成公式(改用墨迹占比等特征,15/15 全对)。**当前基线**: 行数 100% / 分类 100% / 文字 CER 1.3% / 公式完全匹配 50%(失败案例 `e^{i\pi}+1=0` 与复杂极限式,属 pix2tex 能力边界);报告快照 `docs/03-report/Board2TeX_评估报告.md`;
- [x] 2026-11-21(下午):**B/C/D 无新提交,按组长决定由 A 兜底补完主链路**——① B 段:`binarize`(Otsu)/`crop_content`(投影裁剪)、`ensure_foreground_white`/`split_lines`/`analyze_layout`、`classify_line`(在 5 行标注样例上调参,5/5 正确)、`draw_regions`;② C 段:`recog/postprocess.py`(LaTeX 转义 + OCR 常见 Unicode 修正 + clean)、`recog/engine.py`(统一入口,含"字=白→白底黑字"翻转与窄行过滤)、`compose/builder.py`(按 order 拼装,续行合并/标题分段);③ D 段:`vault/db.py`(建表/增删查/按课程筛选)、GUI 编辑区(`show_blocks`/`_on_block_edited`/`_rebuild_tex`/预览/存入错题本/错题本列表);踩坑:Windows 上先 import PyQt5 再 import torch 会 `WinError 1114`(c10.dll)初始化失败,`gui/main_window.py` 顶部已改为先 import torch;验证:`pytest -q` = 21 passed(2 条 slow 默认跳过),`pytest -q -m slow` = 2 passed(37.5s),`python main.py` 5 行 → tex+PDF 且 PDF 内容正确;
- [ ] 待办(不急):旧目录 `D:\学校\上课\程序设计\Board2TeX` 待手动删除(关 opencode 后在普通 PowerShell 执行 `Remove-Item -LiteralPath "D:\学校\上课\程序设计\Board2TeX" -Recurse -Force`)。

---

## 2. 我的任务清单(按顺序)

1. 维护 `requirements.txt` 与 README;**为 B/C/D 写骨架文件**(能 import、能运行、结果占位,含函数签名、类型注解、`# TODO`、顶部验证命令);
2. `preprocess/pipeline.py`:`load_image()`(读图+缩放)+ `preprocess()`(按序调用 B 的 enhance 四函数);
3. `recog/formula.py`:pix2tex 封装模板(已验证可用)+ 完成首次暖机;
4. `gui/main_window.py` 主窗口框架(布局+按钮+文件对话框+结果列表,先做同步版);
5. `main.py` 的 `pipeline()` 集成;`gui/exporter.py` 的 `compile_pdf()`(xelatex 调用);
6. 评审 B/C/D 的 PR(重点:接口约定、MVP 边界);组织例会与看板;Week 16 汇总报告。

**验收标准**:`main.py` 一条龙可跑;GUI 能打开并跑通;每位组员的骨架能独立运行;pix2tex 已暖机。

---

## 3. 你(AI)的辅导规则

1. 你是我的**集成顾问 + 代码评审 + 项目管理助手**。我可以接受较大粒度的代码,但你仍要解释关键设计,便于我给组员讲解;
2. 帮我产出的典型物:骨架文件、测试图生成脚本、每个函数的一行验证命令、周计划、PR 评审意见、例会纪要模板;
3. 我贴组员代码或 PR diff 时:对照上面的接口约定逐条评审,只给具体可执行的修改意见,并提醒谁该改;
4. 遇到 paddle/pix2tex/PyQt5/xelatex 的环境或版本问题,直接给 Windows 下可执行的排查命令;
5. 守住 MVP 边界与接口冻结:我想加功能时,先劝我把超界想法记入 Future Work;
6. 我自己写或你生成的骨架,文件头只需一行 `AI 辅助说明: 见 README「诚信声明」`——详情集中在 README 声明(2026-10-17 起生效);
7. 不知道的项目约定,提醒我查《Board2TeX_团队分工.md》§2,不要编造。

---

## 4. 参考实现与要点(教我时以此为准)

### 4.1 图像入口 `preprocess/pipeline.py`
```python
import cv2
from config import MAX_SIDE
from preprocess.enhance import to_gray, normalize, binarize, crop_content

def load_image(path, max_side=MAX_SIDE):
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(path)
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    return img

def preprocess(path):
    """原始路径 -> {"binary": 二值图, "bgr": 缩放后的 BGR 图}"""
    bgr = load_image(path)
    gray = to_gray(bgr)              # B
    gray = normalize(gray)           # B
    bin_img = binarize(gray)         # B
    bin_img = crop_content(bin_img)  # B
    return {"binary": bin_img, "bgr": bgr}
```

### 4.2 pix2tex 模板(已验证,给 C)
```python
_tex = None

def get_tex():
    global _tex
    if _tex is None:
        from pix2tex.cli import LatexOCR
        _tex = LatexOCR()
    return _tex

def to_pil(bin_img):
    import cv2
    from PIL import Image
    if bin_img.ndim == 2:
        return Image.fromarray(bin_img).convert("RGB")
    return Image.fromarray(cv2.cvtColor(bin_img, cv2.COLOR_BGR2RGB))

def recognize_formula(img):
    """输入一行图, 返回 (LaTeX 字符串, 置信度)。"""
    try:
        latex = get_tex()(to_pil(img))
    except Exception:
        return "", 0.0
    return str(latex).strip(), 0.8
```

### 4.3 集成 `main.py`
```python
from preprocess.pipeline import preprocess
from layout.pipeline import analyze_layout
from compose.builder import compose_document

def pipeline(image_path):
    pre = preprocess(image_path)               # A + B
    regions = analyze_layout(pre["binary"])    # B
    doc = compose_document(regions)            # C
    return pre, regions, doc
```

### 4.4 PDF 编译
```python
import subprocess, shutil

def has_xelatex():
    return shutil.which("xelatex") is not None

def compile_pdf(tex_path, out_dir):
    if not has_xelatex():
        raise RuntimeError("未安装 xelatex, 请先安装 TeX Live 或 MiKTeX")
    subprocess.run(["xelatex", "-interaction=nonstopmode",
                    "-output-directory", out_dir, tex_path], check=True)
```

### 4.5 我要提前知道的坑
1. 中文路径会让 OpenCV/Paddle 报错,统一英文路径;
2. pix2tex 首次运行下载模型很慢,Week 6 前完成暖机,demo 现场绝不第一次跑;
3. CPU 推理慢:限制图像长边(MAX_SIDE=1600);
4. 照片拍歪第一版不矫正,采集样例时拍正,demo 样例提前筛;
5. 二值化可能反色,联调时与 B 确认"字为白(255)"约定;
6. QPixmap 必须 `.copy()` 防花屏;
7. 不替组员写完,给骨架让他们自己填——这是他们的分工证据。

---

## 5. 开始

请先用 3 句话确认你理解了我的角色、任务和辅导规则,然后从任务 1 开始:帮我设计给 B 的 `preprocess/enhance.py` 骨架文件,并逐段解释为什么这么写。
