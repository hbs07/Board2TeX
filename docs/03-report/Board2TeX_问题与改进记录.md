# Board2TeX 问题与改进记录

> 用途:期末汇报素材。按"现象 → 根因 → 解决 → 证据"整理,可直接拆成 PPT 页。
> 口径:全部为本项目开发过程中的真实问题,提交号对应 GitHub `main` 分支。

---

## 1. 一页速览

| # | 问题 | 影响 | 解决 | 证据 |
|---|---|---|---|---|
| 1 | 中文文件名读图失败 | 导入直接报 FileNotFoundError | `np.fromfile + cv2.imdecode` | `cc4f6c2`,新增单测 |
| 2 | Qt 先于 torch 导入 | 点识别时 `c10.dll` 崩溃 | 统一 `torch_preload` 先加载 | `a9794ce` |
| 3 | 预览子进程弹黑框 | 每次编译闪控制台 | `CREATE_NO_WINDOW` | `a9794ce` |
| 4 | 高分屏预览发糊 | 预览文字虚 | 按 `DPR × 逻辑宽` 渲染 | `a9794ce` |
| 5 | 样图是单行中文 | 与 MVP"英文+公式"不符,切行验收不可能通过 | 生成 5 行英文样图 | `bf02b85` |
| 6 | 上下标被切成独立行 | order 错位、整页后续全错 | 碎片合并 `_merge_fragments` | `4b75706` |
| 7 | 短文本行误判公式 | "Limits" 被送进 pix2tex | 改用墨迹占比等特征,15/15 | `4b75706` |
| 8 | 公式被标红但没意义 | pix2tex 置信度固定 0.8,每条公式都红 | 公式改看括号配对/空结果 | `b8c33ad` |
| 9 | 预览显示源码 | 看不出真实排版 | 编译 PDF → 逐页渲染 | `9829064` |
| 10 | 预览太慢 | xelatex 单次 3.2s | 预览改 pdflatex 0.6s + 300ms 防抖 | `176f575` |
| 11 | 编辑后导出旧内容 | 改了字导出还是原识别结果 | 导出前 `_rebuild_tex()` | `bfc89ac` |
| 12 | 图片随窗口变化被裁切 | 只能看到局部 | 保存原 QPixmap 重新适配 | `54408bf` |
| 13 | 印刷体模型读不了手写/双栏 | 真实黑板只切出 1 个乱码块 | 接入视觉大模型「AI 识别」 | `32ab982` |
| 14 | 多张板书无法组织 | 一节课多块黑板无法合成 | 追加导入 / 调整顺序 / 行上移下移 | `654e2a6` `f9b71e3` `f129ce0` |

---

## 2. 工程与环境问题

### 2.1 中文文件名导致"文件不存在"

- **现象**:导入 `微信图片_xxx.jpg` 弹 `FileNotFoundError`,但文件确实存在。
- **根因**:Windows 上 `cv2.imread` 走 ANSI 路径,遇到中文文件名直接返回 `None`;
  代码把 `None` 当成"文件不存在"。
- **修复**:改用字节流读取——

  ```python
  data = np.fromfile(path, dtype=np.uint8)
  img = cv2.imdecode(data, cv2.IMREAD_COLOR)
  ```

  并区分错误:文件不存在 → `FileNotFoundError`;存在但解码失败 → `ValueError`。
- **证据**:`preprocess/pipeline.py`,提交 `cc4f6c2`;新增"中文名复制样图再读取"单测。
- **一句话讲法**:"不是文件丢了,是 OpenCV 不认中文路径。"

### 2.2 Qt 与 torch 的加载顺序导致崩溃

- **现象**:GUI 点「运行识别」时程序直接退出;日志为
  `OSError: [WinError 1114] ... c10.dll` 或 `Windows fatal exception: access violation`。
- **根因**:Windows 上先 `import PyQt5`、再 `import torch`,torch 的 DLL 初始化失败;
  反过来先 torch 再 Qt 就正常。命令行跑 `main.py` 没问题,所以只在 GUI 暴露。
- **修复**:新增 `gui/torch_preload.py`,所有导入 PyQt5 的模块都先导入它。
- **证据**:`gui/torch_preload.py`、`gui/main_window.py` 顶部注释;提交 `a9794ce`。
- **一句话讲法**:"同一个库,导入顺序不同,一个能跑一个崩。"

### 2.3 每次编译弹黑色命令行窗口

- **现象**:实时预览每改一次内容,屏幕闪一个黑框。
- **根因**:GUI 用 `pythonw` 启动(无控制台),而 `xelatex / pdflatex / pdftoppm`
  是控制台程序,Windows 会给每个子进程新建控制台。
- **修复**:统一走 `run_hidden()`,加 `CREATE_NO_WINDOW`。
- **证据**:`gui/exporter.py`、`gui/preview.py`;提交 `a9794ce`。

### 2.4 高 DPI 下预览"发糊"

- **现象**:预览页文字发虚,截图看正常,真实窗口糊。
- **根因**:屏幕 200% 缩放,`devicePixelRatio = 2`;原实现按"逻辑像素"渲染
  (约 1088px),Qt 再铺到 2176 个物理像素上,等于放大 2 倍。
- **修复**:渲染宽 = 逻辑宽 × DPR,并 `pixmap.setDevicePixelRatio(dpr)`,物理像素 1:1。
- **证据**:`gui/preview_pane.py`、`gui/preview.py`;提交 `a9794ce`。

### 2.5 pytest 误把冒烟脚本当测试

- **现象**:`pytest` 一跑就是 4.5 分钟,还会加载 PaddleOCR/pix2tex。
- **根因**:`tools/smoke_test.py` 命中 pytest 的 `*_test.py` 收集规则,导入即执行。
- **修复**:改名 `tools/env_smoke.py`,并加 `pytest.ini` 限定 `testpaths=tests`。
- **证据**:提交 `dee0962` / `ffa0557`。

### 2.6 xelatex 不接受反斜杠路径

- **现象**:Windows 路径 `data\exports\result.tex` 传给 xelatex,
  报 `Undefined control sequence`(把 `\r` 当控制符)。
- **修复**:`compile_pdf` 内统一把 `\` 转 `/`。
- **证据**:`gui/exporter.py`;提交 `16d43fd`。

---

## 3. 算法与数据问题

### 3.1 测试样图与项目边界不一致

- **现象**:`assets/test_text.png` 只有一行中文,而 MVP 是"英文 + 公式";
  同时 B 的"切出多行"验收永远不可能通过。
- **修复**:用脚本生成 5 行英文板书(3 文字 + 2 公式),保留原路径,
  所有既有命令继续有效;生成脚本 `tools/make_test_assets.py`。
- **证据**:提交 `bf02b85`。

### 3.2 上下标碎片导致整页 order 错位

- **现象**:`\sum_{k}` 的下标 `k` 与 Σ 之间有一行空白,被切成独立 Region,
  多出一个"25×33 的小块",后面所有行号整体后移。
- **修复**:`split_lines` 后增加 `_merge_fragments`:间隙 ≤ 上一行高度 40%、
  且本段高度 ≤ 上一行 60% 时并回上一行。
- **证据**:提交 `4b75706`;评估集 4/4 张行数正确。

### 3.3 短文本行被误判成公式

- **现象**:`Limits` 这种短标题被判成 formula,送进 pix2tex 输出乱码。
- **根因**:原规则只看"高宽比",短文本行和公式行一样"紧凑"。
- **修复**:改用 **墨迹占比**(公式留白多)+ 紧凑度 + 字高差异 + 面积离群记分;
  在 15 行标注样例上调参,达到 15/15。
- **证据**:`layout/classify.py`;提交 `4b75706`。

### 3.4 公式行的"低置信度"没有意义

- **现象**:所有公式行都标红,用户无法判断该改哪行。
- **根因**:pix2tex 不输出置信度,代码给了固定经验值 0.8,低于阈值 0.85。
- **修复**:文字行仍看置信度;公式行改看"空结果 / 花括号是否配对",并加图例说明。
- **证据**:`gui/main_window.py`、`gui/style.py`;提交 `b8c33ad`。

### 3.5 印刷体模型无法处理手写/双栏(核心边界)

- **现象**:真实手写双栏黑板(Taylor 公式)自动切行只得到 **1 个 Region**,
  识别结果是整段乱码;PaddleOCR 整图识别置信度仅 **0.61**。
- **根因**:
  1. 行与行之间没有整行空白(手写拥挤 + 上下标),投影切行失效;
  2. 板上每列都有墨迹,整宽投影永远 >0,无法分栏;
  3. PaddleOCR/pix2tex 是印刷体模型,手写数学不在训练分布内。
- **结论**:这不是参数问题,是模型能力边界;调阈值/加合并都救不回来。
- **解决**:新增 **AI 识别**链路,把整图交给视觉大模型(Westlake HPC,OpenAI 兼容接口),
  模型直接返回逐行 JSON;同一张手写板实测 **11 行 / 约 10 秒**,预览可编译。
- **代价与 UI**:AI 要逐页预处理、上传并等待远程推理,所以比本地慢;
  工具栏新增 **Engine** 下拉框(Auto/Local/AI):Auto 有 API 用 AI、否则本地,
  Local 强制离线(印刷体更快),AI 强制视觉模型。用户可按速度/手写支持取舍。
- **证据**:`recog/vlm.py`、`gui/main_window.py`、`gui/style.py`;提交 `32ab982`。

### 3.6 公式识别的已知误差

- **现象**:`x` 被认成 `X`(大小写);`e^{i\pi}+1=0` 稳定识别失败。
- **量化**(合成评估集 15 行):
  - 行数正确 100%
  - 行分类 100%
  - 文字 CER 0.0%(mobile 识别模型)
  - 公式完全匹配 50%,相似度约 70%
- **口径**:合成板书(白底、印刷体、无透视),不代表手机实拍;
  实拍可用率按 `eval/labels.csv` + `--mode manual` 统计。
- **证据**:`docs/03-report/Board2TeX_评估报告.md`、`eval/`。

### 3.7 本地识别慢 + 界面“未响应”(性能与线程)

- **现象**:选 Local 后要等很久,Windows 标题栏出现“未响应”,像死机。
- **根因**:
  1. PaddleOCR 3.x 默认 `PP-OCRv5_server_det + server_rec`(约 165 MB);
     在 CPU 上 server rec 实测约 **50 秒/行**,完全不适合行级输入;
  2. pix2tex 首次冷启动要加载 torch 模型,实测约 **72 秒**(之后约 2 秒);
  3. 识别同步跑在 Qt 主线程,模型加载期间事件循环停住,窗口自然假死。
- **修复**:
  1. 文字改用 `TextRecognition(en_PP-OCRv5_mobile_rec)`,跳过检测;
     模型约 7.6 MB,单行约 **0.7 秒**;
  2. 识别放到后台线程,状态栏显示进度,主窗口保持响应;
  3. PaddleX 全局上下文在主线程、PyQt5 之前初始化,避免
     `PDX has already been initialized`;
  4. 关窗时等待预览编译线程结束,避免退出崩溃。
- **证据**:`recog/ocr_engine.py`、`gui/main_window.py`、`gui/preview_pane.py`。

### 3.8 实拍投影幕布照片本地切不出文字

- **现象**:教室投影幕布照片里有人、桌子、墙,屏幕倾斜且有高光/彩色字;
  本地 layout 只得到很少的 Region,识别结果为空或乱码。
- **根因**:
  1. 本地预处理假设整张图基本是白底黑字板书,Otsu/投影裁剪会被墙、人、桌子带偏;
  2. 屏幕有透视,文字行在图像里是斜的,水平投影切行失效;
  3. 黄色高亮、红蓝字、反光会破坏二值化和行分类。
- **修复**:GUI 增加 **Crop** 四角透视矫正(`gui/crop_dialog.py`):
  用户把四个角拖到屏幕四角,`cv2.getPerspectiveTransform + warpPerspective`
  拉正裁剪后重新识别。实拍/双栏仍优先用 AI 链路。
- **证据**:`gui/crop_dialog.py`、`gui/main_window.py` 的 `on_crop`。

---

## 4. 交互与集成问题

### 4.1 预览只显示源码

- **现象**:点「预览」看到的是一段 LaTeX 文本,不是排版结果。
- **修复**:预览 = 当前 tex → 编译 PDF → 逐页转 PNG → 弹窗/侧栏显示(所见即导出)。
- **证据**:`gui/preview.py`;提交 `9829064`。

### 4.2 实时预览太慢

- **现象**:改一行要等约 4 秒,像卡住。
- **根因**:xelatex 每次完整编译约 **3.2s**(字体加载占大头)。
- **修复**:预览改用 pdflatex(**0.6s**),失败自动回退 xelatex;导出仍用 xelatex;
  再加 300ms 防抖 + 内容未变不重编。实际编辑后约 **1 秒**更新。
- **证据**:`gui/exporter.py`、`gui/preview_pane.py`;提交 `176f575`。

### 4.3 编辑后导出的是旧内容

- **现象**:在界面改了一行,导出的 tex 还是识别原文。
- **修复**:导出/预览前统一 `_rebuild_tex()`,用当前 blocks 重建正文。
- **证据**:`gui/main_window.py`;提交 `bfc89ac`。

### 4.4 图片被裁切

- **现象**:窗口或分隔条一变,左侧原图只显示一部分。
- **根因**:只在导入时按当时控件尺寸缩放一次。
- **修复**:保存原始 QPixmap,尺寸变化时重新等比适配(`_fit_image`)。
- **证据**:提交 `54408bf`。

### 4.5 多张板书的组织

- **追加导入**:只识别新图片,已有内容与手工修改不被覆盖(`append_documents`)。
- **调整顺序**:整张图片拖动/上移下移,不重新识别(`reorder_pages`)。
- **行内移动**:每行 ↑/↓,支持跨页,页大小同步调整(`move_block`)。
- **证据**:`654e2a6`、`f9b71e3`、`f129ce0`。

### 4.6 手动切分功能被移除

- **尝试**:先做了"用户自己框选每一行"的方案(`3e0c67a`)。
- **结果**:能解决切行,但识别仍是印刷体模型,手写公式依旧不可用;
  操作成本高、收益低。
- **决定**:接入 VLM 后删除该功能(`1bb5bab`),保留更自动的「AI 识别」。

---

## 5. 测试与质量

- 测试从最初的 0 条增长到 **38 条快速测试 + 2 条慢速模型测试**:
  - `tests/test_contracts.py`:冻结接口结构守卫;
  - `tests/test_acceptance.py`:每条验收标准对应一个测试;
  - `tests/test_eval_metrics.py`:CER / 公式归一化 / 可用率;
  - `tests/test_vlm_parse.py`:视觉模型 JSON 解析(不联网)。
- 运行方式:

  ```powershell
  python -m pytest -q            # 约 20s,不加载模型
  python -m pytest -q -m slow    # 真跑 OCR/公式模型
  ```

- 测试本身也抓过真 bug:空图 OCR 误走 2.x 回退导致 `TypeError`(`3128b17`)。

---

## 6. 局限与 Future Work

1. **双栏自动切分**:目前依赖视觉模型;本地链路没有做栏分割。
2. **手写识别**:本地模型不可用,需联网调用视觉大模型(有网络/成本约束)。
3. **透视与反光**:已加入手动四角裁剪/透视矫正;自动检测屏幕、反光和遮挡仍属 Future Work。
4. **中文**:模板为 article + 英文;中文板书需换 ctexart + 中文 OCR。
5. **实时性**:预览是"停手后约 1 秒",不是 Typora 式逐键渲染。
6. **评估规模**:合成集 15 行;实拍样本仍偏少。

---

## 7. 期末 pre 可用的三个故事

1. **中文路径**:文件明明在,程序说找不到——最后定位到 OpenCV 的 ANSI 路径限制。
   教训:错误信息要区分"不存在"和"读不了"。
2. **只在真实窗口复现的崩溃**:命令行一切正常,GUI 点识别就退;
   根因是 PyQt5 与 torch 的 DLL 加载顺序。教训:测试要覆盖真实启动路径。
3. **从"1 个乱码块"到"11 行可编辑 LaTeX"**:
   手写双栏黑板让本地模型彻底失效,最终改用视觉大模型;
   同时保留本地链路给印刷体,形成"快/准"两条路线。

---

## 8. 复现与验证命令

```powershell
# 测试
python -m pytest -q
python -m pytest -q -m slow

# 本地识别(印刷体)
python main.py assets/test_text.png data/exports

# 评估
python tools/make_eval_assets.py
python -m eval.run_eval

# AI 识别
# 先配置 B2T_VLM_API_KEY(或 vlm.local.json),GUI 中把 Engine 切到 AI/Auto,再点 Recognize
```
