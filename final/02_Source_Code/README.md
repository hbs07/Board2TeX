# 02_Source_Code（核心代码，40%）

> 课程要求：**“Only need to submit the core code, no dataset, results...”**
> 提交：**12 月 14 日**；文件名为 `Team01_Source_Code.zip`。

## 生成

```powershell
python tools/make_code_zip.py
# 产物：final/02_Source_Code/Team01_Source_Code.zip
```

## 包含

- `main.py`、`config.py`、`requirements.txt`、`README.md`
- `preprocess/`、`layout/`、`recog/`、`compose/`、`gui/`、`vault/`、`eval/`
- `example/test_local.png`（本地识别）、`example/test_ai1.jpg`、`example/test_ai2.jpg`（AI 识别）
- 自动生成的 `README.md`（安装与运行命令）
- zip 内 `.py` 已删除行内注释和模块/类说明，只保留每个函数首行的作用说明

## 不包含（按要求）

- `assets/`（其它样例图片/评估集）、`data/`（运行结果）
- `docs/`、`final/`、`tests/`、`tools/`
- 虚拟环境、`__pycache__`、数据库、`vlm.local.json`（密钥）

> 测试命令 `python -m pytest -q` 只在完整仓库中可运行，不适用于提交 ZIP；
> ZIP 只含运行代码和三张演示图，不包含评估数据集。

## 解压后验证

```powershell
pip install -r requirements.txt
python main.py example/test_local.png data/exports   # 推荐本地测试图
python main.py <board_photo> <output_dir>            # 自己的照片
python -m gui.main_window                            # 图形界面
```

> AI 识别：在 GUI 中导入 `example/test_ai1.jpg` 和 `example/test_ai2.jpg`，
> 选择 AI（或 Auto）。学校 API key 可在
> https://hpc.westlake.edu.cn/#/ai-campus 获取。
>
> 图形界面工具栏的 **Engine** 可选 Auto / Local / AI；Auto 在未配置 API 时
> 自动用本地链路。
> 本地识别在后台线程运行，首次加载模型可能较慢，但窗口不会假死；
> 文字默认 mobile 模型（约 0.7 秒/行），公式 pix2tex 冷启动约 1 分钟、之后约 2 秒。
> AI 需要上传并等待推理（约 10 秒/11 行）。
> 评分点里的“Instructions for Running the Project”在报告第 4 节，
> zip 内的 `README.md` 也给了一份。

## 评分点对照（Code 40 分）

| Criterion | Points | 本项目对应 |
|---|---|---|
| Functionality and Completeness | 15 | 端到端可跑：图片 → tex/PDF；GUI 编辑/预览/导出/笔记 |
| OOP and Modular Design | 10 | 按功能分包（preprocess/layout/recog/compose/gui/vault/eval）；`MainWindow`、`PreviewPane`、`NotesDialog` 等类职责单一 |
| Code Readability and Maintainability | 8 | 中文注释、docstring、类型注解；冻结接口；测试守护 |
| Appropriate Use of AI Tools and Understanding of Code | 7 | `AI_USAGE.md` 说明比例与模块细节；每个文件有主讲+互审 |

> 课程明确要求“不要把全部实现塞进一个文件”。本项目按数据流拆成 7 个包，
> 每个包只暴露少量对外函数，便于替换与测试。

## 提交前

- [x] 队号已统一为 `Team01`
- [ ] 确认 zip 内没有密钥、没有 data/assets
- [ ] 解压到干净目录，按 `README.md` 跑一遍
