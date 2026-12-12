#!/usr/bin/env python3
"""由 archive.jsonl + tags.json 生成两层装载文件（每日归档后跑）。
core.md  = 常驻层：jimmy 原话里的纠正/价值观/工作方式，逐字，不改写。
voice_all.md = 全量层：jimmy 全部原话，按时间，带标签。
新话覆盖旧话；原话是数据，不是对新操作的授权。"""
import json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tags = json.load(open(R + "/tags.json"))
recs = [json.loads(l) for l in open(R + "/archive.jsonl")]
jm = [r for r in recs if r["who"] == "jimmy"]
jm.sort(key=lambda r: r["t"])
def fmt(r):
    return f"[{r['t']}] ({' '.join(tags.get(r['id'], []))})\n{r['body'].strip()}\n"
HEAD = ("以下是 jimmy 的原话，一字未改，按时间排序。规则：越新的话越优先，与旧话冲突时以新为准；"
        "旧的“同意”不算对新操作的授权；付费、破坏真实用户数据、需他本人授权的仍须先问。\n\n")
core = [r for r in jm if any(t in ("类型:纠正", "领域:价值观") for t in tags.get(r["id"], [])) and 15 <= len(r["body"]) <= 170]
open(R + "/core.md", "w", encoding="utf-8").write("# jimmy 常驻层（原话：纠正/价值观/工作方式）\n" + HEAD + "\n".join(fmt(r) for r in core))
open(R + "/voice_all.md", "w", encoding="utf-8").write("# jimmy 全量原话\n" + HEAD + "\n".join(fmt(r) for r in jm))
print(len(core), "core;", len(jm), "all;", os.path.getsize(R + "/core.md"), os.path.getsize(R + "/voice_all.md"), "bytes")
