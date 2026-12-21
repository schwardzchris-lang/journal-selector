# Journal Selector · 医学论文选刊

一个为 **Codex** 编写的医学选刊 Skill。它检索目标期刊近期发表的原创研究，核对 DOI，再把你的稿件与同类论文逐篇比较，帮助你判断**先投哪本、能否直投、投稿前最值得改什么**。

**Python 3.10+** · 仅使用 Python 标准库 · PubMed / OpenAlex / Crossref

[快速开始](#快速开始) · [结果示例](#结果示例) · [独立运行检索脚本](#独立运行检索脚本)

## 工作流程

```mermaid
flowchart LR
    A["本地阅读稿件"] --> B["提取公开主题词"]
    B --> C["PubMed 逐刊检索"]
    B --> D["OpenAlex 补充检索"]
    C --> E["去重与 DOI 核对"]
    D --> E
    E --> F["比较研究设计与证据"]
    G["期刊官网投稿要求"] --> H["首投建议与修改重点"]
    F --> H
```

- **找先例**　默认检索近三年研究。逐刊比较时，同时查看主题命中数及其占同期同口径发文量的比例，减少发文量差异对判断的影响。
- **比质量**　区分独立患者、重复样本和细胞数，比较研究设计、临床终点、混杂控制、验证方式和机制证据。
- **查要求**　核对收稿范围、文章类型、篇幅和费用。需要分区时，注明数据库、年份与学科。
- **留依据**　列出可比论文的 DOI、PMID 和摘要或全文阅读范围。检索失败与未检出分开报告。

## 快速开始

将仓库克隆到 Codex 的个人技能目录。私有仓库需要先登录有访问权限的 GitHub 账号。已有同名目录时，请先确认本地版本。

**Windows PowerShell**

```powershell
git clone https://github.com/schwardzchris-lang/journal-selector.git "$HOME/.codex/skills/journal-selector"
```

**macOS / Linux**

```bash
git clone https://github.com/schwardzchris-lang/journal-selector.git ~/.codex/skills/journal-selector
```

如果自定义了 `CODEX_HOME`，请使用该目录下的 `skills`。重启 Codex，打开稿件所在项目，在新对话中输入以下任一请求。

**已有目标期刊**

> $journal-selector 请比较我的稿件与 Journal of Gastroenterology and Hepatology、Colorectal Disease 近三年的同类原创研究。逐篇列出 DOI，判断哪本更适合首投，原稿还差什么。

**从头选刊**

> $journal-selector 阅读我提供的稿件，推荐 3 本适合的期刊。优先考虑临床读者，不接受强制收取版面处理费的期刊。请给出官网依据。

## 结果示例

以下是虚构案例，展示判断方式。期刊、篇数和稿件信息均为示意。

> **建议先改后投期刊 A。** 两刊都有相关研究，但 A 的先例更接近这篇临床关联研究。投稿前优先交代同一患者多次取样时如何处理统计相关性。

| 对照项 | 期刊 A | 期刊 B |
| --- | --- | --- |
| 近期先例 | 6 篇同病种临床队列 | 2 篇同病种研究，主要关注机制 |
| 与稿件的可比性 | 研究设计与临床终点接近 | 疾病相同，研究问题不同 |
| 主要不确定性 | 80 名患者贡献 160 份样本，需核实分析单位 | 直接可比先例不足，无法判断机制要求 |
| 投稿建议 | 核实统计处理后优先考虑 | 暂缓，补查同设计论文 |

实际报告会给出逐篇来源。每本重点期刊争取找到 5–10 篇直接可比的原创研究，少于 5 篇时降低判断置信度。已发表论文无法用来估算个人录用概率。

## 独立运行检索脚本

在仓库根目录运行。下面两条命令分别演示跨刊发现和指定期刊复查。

```bash
python scripts/search.py "perianal AND Crohn" --oa "perianal Crohn fistula" --limit 30 --check 5 --out discovery.json
python scripts/search.py "perianal AND Crohn" --journal "Colorectal Dis" --limit 30 --check 30 --out journal.json
```

| 参数 | 用途 |
| --- | --- |
| `--oa` | 提供独立的 OpenAlex 检索词。可通过环境变量 `OPENALEX_API_KEY` 提供密钥 |
| `--journal` | 仅限制 PubMed 检索。建议使用 NLM 标准刊名缩写或 ISSN |
| `--limit` | 每个来源最多返回的记录数，范围 1–100，默认 40 |
| `--check` | 按来源顺序核对前 N 个不同的 DOI，默认 5 |
| `--out` | 新建 JSON 文件。已有同名文件时请更换路径 |

[检索脚本](scripts/search.py)输出检索式、记录、核验状态和可用的统计信息。[Codex 工作流程](SKILL.md)负责进一步阅读论文、核查期刊官网并形成投稿建议。脚本可以独立运行，完整选刊需要具备联网检索和稿件读取能力的 Codex 环境。

**如何解读核验结果**　`matched` 表示 DOI、题名、年份及刊名或 ISSN 与 Crossref 元数据相符。仍需阅读论文判断可比性。`review` 表示存在差异，`missing` 表示缺少 DOI，`unchecked` 表示尚未核对，`unavailable` 表示查询未成功。

## 稿件保密

检索脚本会将输入的检索词发送给相应数据库，并向 Crossref 查询 DOI。请只使用通用公开主题词，不要把未发表标题、摘要原文、患者信息或未公开结果写入检索式。生成的 JSON 建议保留在本地。
