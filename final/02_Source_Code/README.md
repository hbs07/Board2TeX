# 02_Source_Code（核心代码，40%）

> 课程要求：**“Only need to submit the core code, no dataset, results...”**
> 提交：**12 月 14 日**；文件名为 `TeamXX_Source_Code.zip`（把 XX 换成实际队号）。

## 生成

```powershell
python tools/make_code_zip.py
# 产物：final/02_Source_Code/TeamXX_Source_Code.zip
```

## 包含

- `main.py`、`config.py`、`requirements.txt`、`README.md`
- `preprocess/`、`layout/`、`recog/`、`compose/`、`gui/`、`vault/`、`eval/`
- 自动生成的 `README.md`（安装与运行命令）

## 不包含（按要求）

- `assets/`（样例图片/评估集）、`data/`（运行结果）
- `docs/`、`final/`、`tests/`、`tools/`
- 虚拟环境、`__pycache__`、数据库、`vlm.local.json`（密钥）

## 解压后验证

```powershell
pip install -r requirements.txt
python main.py <board_photo> <output_dir>     # 生成 result.tex / result.pdf
python -m gui.main_window                     # 图形界面
```

> 评分点里的“Instructions for Running the Project”在报告第 5 节，
> zip 内的 `README.md` 也给了一份。

## 提交前

- [ ] 把 `TeamXX` 改成实际队号
- [ ] 确认 zip 内没有密钥、没有 data/assets
- [ ] 解压到干净目录，按 `README.md` 跑一遍
