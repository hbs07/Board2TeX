# 代码材料（40%）

> 提交：**12 月 14 日**。建议 zip 命名 `Board2TeX_code.zip`。

## 打包范围

**包含**

- 源码：`main.py`、`config.py`、`preprocess/`、`layout/`、`recog/`、`compose/`、`gui/`、`vault/`、`eval/`
- 测试：`tests/`、`pytest.ini`
- 工具：`tools/`（环境检查、样例生成、图标、打包）
- 运行说明：`README.md`、`requirements.txt`
- 样例图片：`assets/`

**排除**

- 虚拟环境（`.venv_b2t/`）、`__pycache__`、`.pytest_cache`
- 运行产物（`data/`）、测试照片（`example/`）、数据库（`*.db`）
- 本地密钥（`vlm.local.json`）

## 生成 zip

```powershell
python tools/make_code_zip.py
# 产物: final/02_code/Board2TeX_code.zip
```

## 验收（提交前必须做）

```powershell
# 解压到干净目录后
python -m venv .venv
.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
python -m pytest -q          # 期望: 42 passed
python main.py assets/test_text.png data/exports
```

> 若评审机器没有 PaddleOCR/pix2tex，可只跑 `pytest -q -m "not slow"`，
> 并说明完整识别需要模型依赖。
