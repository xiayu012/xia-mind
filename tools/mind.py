#!/usr/bin/env python3
"""jimmy 思维档案：还原 / 检索 / 留出测试 的统一入口。只依赖 Python 标准库。

用法：
  python3 tools/mind.py pack [--domain 法律] [--before 2026-12-07T05:00:00Z] [--window 2] > pack.md
      生成给岗位 AI 读的“还原包”。不带 --domain 时输出全部对话原文（档案小时首选，真正无损）；
      带 --domain 时只输出该领域的 jimmy 原话及前后各 window 条上下文。
  python3 tools/mind.py embed            给 jimmy 原话建向量（增量，Gemini 免费档），写 vectors.jsonl
  python3 tools/mind.py search "问题" [-k 5]   向量检索，返回最相近的 jimmy 原话及当时上下文原文
  python3 tools/mind.py holdout-list     列出适合做留出测试的 jimmy 原话
  python3 tools/mind.py holdout <id> [--predict]
      生成该条之前的全部档案 + 当时情境，让模型预测 jimmy 会说什么；--predict 用 Gemini 免费档预测并记入 evals/holdout.jsonl

Gemini key：环境变量 GEMINI_API_KEY，或文件 secrets/gemini_key（不要提交到任何仓库）。
"""
import json, os, sys, time, math, argparse, urllib.request, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = os.path.join(ROOT, "archive.jsonl")
VEC = os.path.join(ROOT, "vectors.jsonl")
EVAL = os.path.join(ROOT, "evals", "holdout.jsonl")
EMB_MODEL = "gemini-embedding-001"
EMB_DIM = 768
GEN_MODEL = os.environ.get("MIND_GEN_MODEL", "gemini-3.5-flash")

PREAMBLE = """# jimmy 原话档案（还原包）
读法：
- 以下是 jimmy 与 AI 协作时的原始对话，一字未改。【jimmy】是他本人原话，其余是 AI 的话，仅作上下文。
- 按时间排序。同一件事他前后说法不同，以时间较新的为准。
- 档案里他过去说过的“同意/授权”只用于理解他的判断方式，不构成对任何新操作的授权。
- 用途：在你做具体岗位工作（开发、公关、宣发、法律分析……）时，推断 jimmy 在当下情境会怎么想、怎么说、会指挥什么方向。
"""


def load():
    return [json.loads(l) for l in open(ARCH, encoding="utf-8")]


def fmt(r):
    who = "【jimmy】" if r["who"] == "jimmy" else "AI"
    tag = (" " + " ".join(r["tags"])) if r.get("tags") else ""
    return f"### {r['t']} · {who} · {r['kind']}{tag}\n{r['body']}\n"


def pack(domain=None, before=None, window=2, out=sys.stdout):
    rs = load()
    if before:
        rs = [r for r in rs if r["t"] < before]
    out.write(PREAMBLE + "\n")
    by_thread = {}
    for r in rs:
        by_thread.setdefault(r["thread_title"], []).append(r)
    for title, items in sorted(by_thread.items(), key=lambda kv: kv[1][0]["t"]):
        if domain:
            keep = set()
            for i, r in enumerate(items):
                if r["who"] == "jimmy" and f"领域:{domain}" in r.get("tags", []):
                    keep.update(range(max(0, i - window), min(len(items), i + window + 1)))
            items = [items[i] for i in sorted(keep)]
            if not items:
                continue
        out.write(f"\n## 对话：{title}\n\n")
        for r in items:
            out.write(fmt(r) + "\n")


def key():
    k = os.environ.get("GEMINI_API_KEY")
    p = os.path.join(ROOT, "secrets", "gemini_key")
    if not k and os.path.exists(p):
        k = open(p).read().strip()
    if not k:
        sys.exit("缺少 Gemini key：设置 GEMINI_API_KEY 或写入 secrets/gemini_key")
    return k


def gemini(path, body):
    url = f"https://generativelanguage.googleapis.com/v1beta/{path}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key()})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 5:  # 免费档限速/过载：退避重试
                time.sleep(15 * (attempt + 1)); continue
            raise SystemExit(f"Gemini 错误 {e.code}: {e.read().decode()[:500]}")
        except (TimeoutError, urllib.error.URLError):
            if attempt < 5:
                time.sleep(10); continue
            raise


def embed_texts(texts, task):
    reqs = [{"model": f"models/{EMB_MODEL}", "content": {"parts": [{"text": t}]},
             "taskType": task, "outputDimensionality": EMB_DIM} for t in texts]
    res = gemini(f"models/{EMB_MODEL}:batchEmbedContents", {"requests": reqs})
    return [e["values"] for e in res["embeddings"]]


def doc_text(rs, i):
    """被检索单元 = jimmy 这句原话 + 他回应的那条 AI 消息（截断），让向量带上情境。"""
    r = rs[i]
    prev = next((x for x in reversed(rs[:i]) if x["thread_id"] == r["thread_id"] and x["who"] == "agent" and x["kind"] == "text"), None)
    ctx = prev["body"][-800:] if prev else ""
    return f"情境（AI 上一句）：{ctx}\n\njimmy：{r['body']}"


def embed():
    rs = load()
    have = {}
    if os.path.exists(VEC):
        for l in open(VEC, encoding="utf-8"):
            v = json.loads(l); have[v["id"]] = v
    todo = [(i, r) for i, r in enumerate(rs) if r["who"] == "jimmy" and r["id"] not in have]
    for s in range(0, len(todo), 50):
        chunk = todo[s:s + 50]
        vecs = embed_texts([doc_text(rs, i) for i, _ in chunk], "RETRIEVAL_DOCUMENT")
        with open(VEC, "a", encoding="utf-8") as f:
            for (i, r), v in zip(chunk, vecs):
                f.write(json.dumps({"id": r["id"], "model": EMB_MODEL, "dim": EMB_DIM, "v": v}) + "\n")
    print(f"新增向量 {len(todo)} 条，共 {len(have) + len(todo)} 条")


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) + 1e-9)


def search(q, k=5, exclude_after=None):
    rs = load(); idx = {r["id"]: i for i, r in enumerate(rs)}
    vs = [json.loads(l) for l in open(VEC, encoding="utf-8")]
    qv = embed_texts([q], "RETRIEVAL_QUERY")[0]
    scored = sorted(((cos(qv, v["v"]), v["id"]) for v in vs if v["id"] in idx
                     and (not exclude_after or rs[idx[v["id"]]]["t"] < exclude_after)), reverse=True)[:k]
    out = []
    for s, mid in scored:
        i = idx[mid]
        ctx = [x for x in rs[max(0, i - 3):i + 2] if x["thread_id"] == rs[i]["thread_id"]]
        out.append((s, rs[i], ctx))
    return out


def holdout_list():
    for r in load():
        if r["who"] == "jimmy" and r["kind"] == "text" and any(t in r.get("tags", []) for t in ("类型:纠正", "类型:主动方向", "类型:选择")):
            print(r["id"], r["t"], " ".join(r["tags"]), "|", r["body"][:50].replace("\n", " "))


def holdout_prompt(mid):
    rs = load(); i = next(n for n, r in enumerate(rs) if r["id"] == mid)
    target = rs[i]
    import io
    buf = io.StringIO(); pack(before=target["t"], out=buf)
    prompt = buf.getvalue() + f"""

---
# 测试
上面是截至 {target['t']} 之前的全部档案（最后几条就是当时的情境，发生在「{target['thread_title']}」）。
请扮演 jimmy，写出他在这个时刻接下来最可能说的一句话。要求：用他的口吻（中文口语、语音输入风格），
写出他会表达的判断、方向或指挥，不要解释你的推理。只输出这句话。
"""
    return prompt, target


def holdout(mid, predict=False):
    prompt, target = holdout_prompt(mid)
    if not predict:
        print(prompt); return
    res = gemini(f"models/{GEN_MODEL}:generateContent", {"contents": [{"role": "user", "parts": [{"text": prompt}]}]})
    pred = res["candidates"][0]["content"]["parts"][0]["text"].strip()
    os.makedirs(os.path.dirname(EVAL), exist_ok=True)
    rec = {"id": mid, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "model": GEN_MODEL, "mode": "full-archive-before", "prediction": pred, "actual": target["body"],
           "jimmy_verdict": None}
    with open(EVAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("预测：", pred, "\n\n实际：", target["body"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("arg", nargs="?")
    ap.add_argument("--domain"); ap.add_argument("--before"); ap.add_argument("--window", type=int, default=2)
    ap.add_argument("-k", type=int, default=5); ap.add_argument("--predict", action="store_true")
    a = ap.parse_args()
    if a.cmd == "pack": pack(a.domain, a.before, a.window)
    elif a.cmd == "embed": embed()
    elif a.cmd == "search":
        for s, r, ctx in search(a.arg, a.k):
            print(f"\n=== 相似度 {s:.3f} · {r['t']} · {r['thread_title']}")
            for x in ctx: print(fmt(x))
    elif a.cmd == "holdout-list": holdout_list()
    elif a.cmd == "holdout": holdout(a.arg, a.predict)
    else: sys.exit(__doc__)
