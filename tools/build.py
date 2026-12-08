#!/usr/bin/env python3
"""把 raw/*.txt（原文层，一字不改）解析成 archive.jsonl（结构化档案）。

原文层格式：
  #source=... / #title=... / #thread_id=...   文件头
  @@@ id=<消息id> | t=<UTC时间> | who=<jimmy|agent> | kind=<text|decision|activity|status>
  <正文，原样，多行>
  （空行后接下一条 @@@）

派生层（随时可重建，不改原文）：
  archive.jsonl  所有消息，按时间排序，带 thread 信息和领域标签
  tags.json      jimmy 原话的领域标签（id -> [标签]），人工/模型标注，可改
  stats.json     统计
"""
import json, re, sys, glob, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HDR = re.compile(r"^@@@ id=(\S+) \| t=(\S+) \| who=(\w+) \| kind=(\w+)\s*$")


def parse_file(path):
    meta, recs, cur, body = {}, [], None, []
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    def flush():
        if cur is not None:
            # 去掉记录之间的分隔空行（正文末尾的空行），正文内部原样保留
            while body and body[-1] == "":
                body.pop()
            cur["body"] = "\n".join(body)
            recs.append(cur)
    for ln in lines:
        m = HDR.match(ln)
        if m:
            flush()
            cur = dict(id=m[1], t=m[2], who=m[3], kind=m[4])
            body = []
        elif cur is None:
            if ln.startswith("#") and "=" in ln:
                k, v = ln[1:].split("=", 1)
                meta[k.strip()] = v.strip()
        else:
            body.append(ln)
    flush()
    for r in recs:
        r["source"] = meta.get("source")
        r["thread_id"] = meta.get("thread_id")
        r["thread_title"] = meta.get("title")
        r["file"] = os.path.basename(path)
    return meta, recs


def main():
    tags = {}
    tp = os.path.join(ROOT, "tags.json")
    if os.path.exists(tp):
        tags = json.load(open(tp, encoding="utf-8"))
    seen, out, dup = {}, [], 0
    for p in sorted(glob.glob(os.path.join(ROOT, "raw", "*.txt"))):
        _, recs = parse_file(p)
        for r in recs:
            if r["id"] in seen:
                dup += 1
                # 线程根消息会同时出现在项目聊天和线程里：保留第一次出现，记下另一个位置
                seen[r["id"]].setdefault("also_in", []).append(r["thread_id"])
                continue
            datetime.datetime.fromisoformat(r["t"].replace("Z", "+00:00"))  # 校验时间
            assert r["who"] in ("jimmy", "agent"), r
            r["tags"] = tags.get(r["id"], [])
            seen[r["id"]] = r
            out.append(r)
    out.sort(key=lambda r: (r["t"], r["id"]))
    with open(os.path.join(ROOT, "archive.jsonl"), "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    j = [r for r in out if r["who"] == "jimmy"]
    untagged = [r["id"] for r in j if not r["tags"]]
    stats = dict(
        built_at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        messages=len(out), jimmy_messages=len(j),
        jimmy_chars=sum(len(r["body"]) for r in j),
        all_chars=sum(len(r["body"]) for r in out),
        threads=sorted({r["thread_title"] for r in out}),
        first=out[0]["t"] if out else None, last=out[-1]["t"] if out else None,
        duplicates_merged=dup, untagged_jimmy=untagged,
    )
    json.dump(stats, open(os.path.join(ROOT, "stats.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != "untagged_jimmy"}, ensure_ascii=False, indent=1))
    print("untagged jimmy:", len(untagged))


if __name__ == "__main__":
    main()
