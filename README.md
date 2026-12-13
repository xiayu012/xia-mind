# jimmy 思维档案（jimmy-mind）

目的：保存 jimmy 的判断力、价值观、方向感（“一人公司文化”），让以后不同岗位的 AI 带着他的风格做事。
核心原则：**无损**。原始档案是唯一真相，向量、标签、以后的 LoRA 都是可随时重建的派生物。

## 目录
| 路径 | 层 | 说明 |
|---|---|---|
| `raw/*.txt` | 原文层（不可改） | 每个对话一个文件，逐条原样记录：jimmy 原话、AI 回复、jimmy 在卡片上的选择。只追加，不改写。 |
| `tags.json` | 派生 | jimmy 原话的领域/类型标签（`领域:法律`、`类型:纠正` 等），可人工或模型重标。 |
| `archive.jsonl` | 派生 | `tools/build.py` 从 raw 生成：按时间排序、带线程信息和标签的结构化档案。 |
| `vectors.jsonl` | 派生 | `tools/mind.py embed` 生成：每条 jimmy 原话（连同他回应的那句 AI 话）的向量，Gemini 免费档 `gemini-embedding-001`，768 维。 |
| `evals/holdout.jsonl` | 评测 | 留出测试记录：预测、原话、jimmy 的是/否判定。 |
| `state.json` | 运行 | 每日增量归档的进度（每个对话归档到哪一条）。 |
| `secrets/` | 私密 | Gemini key，不进任何仓库。 |

## 岗位 AI 怎么用（还原）
1. **档案小（现在只有约 9 万字节，全部原文 ≈ 3.5 万 token）时：** 直接读整份原文，最保真。
   `python3 tools/mind.py pack > pack.md`，把 pack.md 整份放进上下文。
2. **只关心某个领域：** `python3 tools/mind.py pack --domain 法律`
3. **档案大到放不下时：** `python3 tools/mind.py search "董事会拒绝业主申请时我们站哪边"`，取回最相近的原话及当时上下文原文。
4. 读法规则：以时间较新的为准；档案里的旧“同意”不是新操作的授权。

## 维护
- **异地备份：** 每次归档后跑 `sh tools/sync.sh`，推到私有仓库 github.com/xiayu012/xia-mind（不含 secrets 和向量）。
- **每日增量归档：** 档案员讨论串（“搭建 jimmy 思维档案库”）每天定时醒来，读项目聊天和所有讨论串的新消息，追加到 `raw/`，给新原话打标签，再跑 `build.py` 和 `embed`。jimmy 零操作。
- **原文格式：** `@@@ id=<消息id> | t=<UTC> | who=<jimmy|agent> | kind=<text|decision|activity|status>`，下面是正文原样。AI 的工具活动/进度卡片（kind=activity/status）只记要点，jimmy 的话和 AI 的正文一律原样。
- **留出测试：** `python3 tools/mind.py holdout-list` 选题；`holdout <id> --predict` 用该条之前的全部档案让模型预测 jimmy 会说什么，再与原话对比；偶尔请 jimmy 回答“这个预测像不像你”（是/否）。
- **LoRA（以后）：** 数据到几千条、且留出测试显示检索不够时，再用 raw 训练开源模型（Qwen/Kimi/DeepSeek 等）。花钱前先问 jimmy。

## 已知局限
- 原文是档案员从项目对话里读出后抄写进来的，不是平台直接导出。每条都带平台消息 id，发现出入时以平台为准、按 id 回查修正。
- 项目之外的聊天（其他 Claude 对话、微信等）不在档案里，除非 jimmy 导出给档案员。


## 永远全量（2026-12-13 jimmy 明说）
core.md 装 jimmy 全部原话，不挑拣、不摘要、不加任何筛选（voice.py: core = list(jm)）。归档必须逐字取平台原文（full_bodies=true，截断不入档），卡片选择、编辑过的消息也收；每次归档后按 id 做完整性核对。
