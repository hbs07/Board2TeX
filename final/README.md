# 期末提交材料 · Board2TeX

> 依据课程 **Team Project Criteria**（Submission Requirements）整理：
>
> - **Final-term 70%** = Report **10%** + Code **40%** + Presentation **50%**
> - 提交：**Slides 12 月 13 日**；**Report / AI_USAGE.md / Code 12 月 14 日**
> - 答辩：**14 分钟**（12 分钟展示 + 2 分钟 Q&A），时间严格控制
> - 时间地点：12/14、12/17、12/21、12/24；周一 16:10–17:45 E13-505，周四 18:30–20:05 H6-301
> - TA：Yanqing Shi（shiyanqing@westlake.edu.cn）
> - 逾期 PPT 不接受，且会扣分

---

## 官方目录结构（TeamXX = 队号，提交前替换）

```
TeamXX_Board2TeX/
├── 01_Report/
│   └── TeamXX_Report.pdf          # ≤ 2 页
├── 02_Source_Code/
│   └── TeamXX_Source_Code.zip     # 仅核心代码，无 dataset/results
├── 03_AI_Usage/
│   └── AI_USAGE.md
└── 04_Presentation/
    └── TeamXX_Presentation.pptx
```

本仓库的 `final/` 对应上述结构：

```
final/
├── README.md
├── 01_Report/
│   ├── TeamXX_Report.tex            # 英文 LaTeX 源文件
│   ├── TeamXX_Report.pdf            # 英文 PDF（≤2 页）
│   ├── TeamXX_Report_zh.tex         # 中文 LaTeX 源文件
│   ├── TeamXX_Report_zh.pdf         # 中文 PDF（≤2 页）
│   ├── README.md                    # 报告材料说明
│   └── 最终报告大纲.md               # 结构与素材
├── 02_Source_Code/
│   ├── README.md                  # 打包范围与验收
│   └── TeamXX_Source_Code.zip     # 由 tools/make_code_zip.py 生成（gitignore）
├── 03_AI_Usage/
│   ├── AI_USAGE.md                # 英文版（提交用）
│   └── AI_USAGE.zh.md             # 中文阅读版
└── 04_Presentation/
    └── 12分钟答辩大纲.md           # 转成 TeamXX_Presentation.pptx
```

> 个人答辩代码清单在 `docs/03-report/member-guides/`（内部材料，不进提交包）。

---

## 评分点对照

### Report（10 分，≤2 页）

| Criterion | Points |
|---|---|
| Project Overview and Objectives | 2 |
| System Architecture and Design | 2 |
| Explanation of Key Code Modules and Implementation | 4 |
| Instructions for Running the Project | 2 |

### Code（40 分）

| Criterion | Points |
|---|---|
| Functionality and Completeness | 15 |
| OOP and Modular Design | 10 |
| Code Readability and Maintainability | 8 |
| Appropriate Use of AI Tools and Understanding of Code | 7 |

### Presentation（50 分）

| Criterion | Points |
|---|---|
| Project Innovation and Practicality | 15 |
| Project Planning and Completeness | 10 |
| Presentation Quality | 10 |
| Project Demonstration and Functionality | 10 |
| Q&A and Understanding of the Project | 5 |

---

## 提交前检查清单

- [ ] **12/13**：`TeamXX_Presentation.pptx` 按时提交（逾期不收）
- [ ] **12/14**：`TeamXX_Report.pdf`（≤2 页）提交
- [ ] **12/14**：`TeamXX_Source_Code.zip` 提交（仅核心代码）
- [ ] **12/14**：`AI_USAGE.md` 提交
- [ ] `AI_USAGE.md` 必须包含：AI 工具与用途、**AI 生成/辅助代码的估算比例**、**每个主要模块的 AI 使用细节**
- [ ] 队号 `XX` 已全部替换
- [ ] 代码 zip 解压后按包内 `README.md` 能跑
- [ ] 报告写清架构、关键模块、运行方式（对应 10 分表）
- [ ] 每位成员都能讲自己模块的代码（TA 可能点名提问）
- [ ] 代码归属/互审覆盖检查通过（内部质量保障）

## 答辩重要提醒（来自课程要求）

- 12 分钟展示 + 2 分钟 Q&A，**严格计时**；
- **必须演示真实功能**，不能只放截图；
- 所有成员都要理解实现，**TA/老师可能点名任意成员**回答技术问题；
- PPT 逾期不收；演示前准备好本地样例与导出的 PDF 兜底。

---

## 生成命令

```powershell
python tools/make_code_zip.py        # final/02_Source_Code/TeamXX_Source_Code.zip
python tools/check_code_ownership.py # 每个 .py 都有主讲+互审
python -m pytest -q                  # 44 passed
```
