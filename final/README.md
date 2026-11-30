# 期末提交材料 · Board2TeX

> 依据课堂要求（Team Project 期末页）整理：
>
> - **Final-term 70%** = Report **10%** + Code **40%** + Presentation **50%**
> - **提交时间**：Slides **12 月 13 日**；Report & Code **12 月 14 日**
> - **答辩**：**14 分钟** = 12 分钟展示 + 2 分钟 Q&A
> - **时间地点**：12/14、12/17、12/21、12/24；周一 16:10–17:45 E13-505，周四 18:30–20:05 H6-301
> - **TA**：Yanqing Shi（shiyanqing@westlake.edu.cn）

---

## 目录结构

```
final/
├── README.md                 # 本文件：要求、清单、命名
├── 01_report/                # 报告材料（10%）
│   ├── README.md             # 材料清单 + 现有文档索引
│   └── 最终报告大纲.md        # 建议章节与素材来源
├── 02_code/                  # 代码（40%）
│   └── README.md             # 打包范围、运行方式、脚本用法
├── 03_slides/                # 演示（50%）
│   └── 12分钟答辩大纲.md      # 时间分配 + 每页要点
└── 04_member_guides/         # 每人一份（答辩自查）
    ├── 答辩代码清单_A.md
    ├── 答辩代码清单_B.md
    ├── 答辩代码清单_C.md
    ├── 答辩代码清单_D.md
    └── 代码归属与互审表.md    # 每个 .py 的主讲 + 互审（自动检查）
```

## 提交前检查清单

- [ ] **12/13**：slides 导出 PDF 并提交（按课程平台要求命名）
- [ ] **12/14**：报告 PDF + 代码 zip 提交
- [ ] 代码 zip 在干净目录解压后能按 README 跑通（至少 `python -m pytest -q`）
- [ ] `python tools/check_code_ownership.py` 通过（每个 .py 都有主讲+互审）
- [ ] 报告里写清：系统架构、评估数据与口径、AI 辅助声明
- [ ] 演示现场自带样例图片与一份已导出的 PDF（防止现场网络/API 不可用）
- [ ] 每人能讲自己那份 `04_member_guides` 里的 3 个函数

## 命名建议

| 材料 | 建议文件名 |
|---|---|
| 报告 | `Board2TeX_Report.pdf` |
| 代码 | `Board2TeX_code.zip` |
| 演示 | `Board2TeX_Slides.pdf` |

## 代码打包

```powershell
python tools/make_code_zip.py
# 产物: final/02_code/Board2TeX_code.zip（已自动排除虚拟环境、data、缓存、密钥）
```

## 答辩分工（速查）

| 人 | 主讲内容 | 自查文档 |
|---|---|---|
| A 胡秉善 | 项目概述、架构、集成/预览/导出、演示 | `04_member_guides/答辩代码清单_A.md` |
| B 郭佳欣 | 图像增强、切行、分类 | `04_member_guides/答辩代码清单_B.md` |
| C 陶谱州 | OCR/公式识别、LaTeX 合成 | `04_member_guides/答辩代码清单_C.md` |
| D 李若宸 | 编辑/合并/撤销、笔记、评估 | `04_member_guides/答辩代码清单_D.md` |
