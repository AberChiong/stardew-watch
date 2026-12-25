#!/usr/bin/env python3
"""Compile scraped wiki JSON into Chinese guide markdown files.

Run with LLM_API_KEY configured:

    python3 /tmp/compile_guides.py \
        --src /tmp/scrape/out --out /tmp/scrape/guides
"""
import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv('OPENAI_BASE_URL', '').rstrip('/')
API_URL = os.getenv('LLM_API_URL') or (BASE_URL or 'https://api.deepseek.com/v1') + '/chat/completions'
MODEL = os.getenv('LLM_MODEL') or 'deepseek-chat'
API_KEY = os.getenv('LLM_API_KEY') or os.getenv('DEEPSEEK_API_KEY') or os.getenv('OPENAI_API_KEY', '')
CA_FILE = os.getenv('SSL_CERT_FILE')
MAX_TOKENS = 30000

HEADER = "以下是一份从星露谷物语 wiki 抓取的 JSON 数据。请把它编成一份**给 AI 助手看的中文速查攻略**，要求：\n"
FOOTER = (
    "\n输出要求：只输出 markdown 正文（不要代码块包裹、不要解释）。"
    "条目按对决策最有用的顺序排。物品/人名用「中文名（EnglishName）」格式（wiki 数据是英文名，"
    "常见物品请翻译成官方中文名，没把握的保留英文）。数字必须来自数据，不要编造或估算没给的字段。"
    "全文控制在 6000 字符以内，宁可精简不要废话。开头一行 `# 标题` + 一句话说明这份表怎么用。"
)

TASKS = {
    "crops.json": (
        "作物利润.md",
        HEADER
        + "主题是作物经济速查。按季节分节（春夏秋冬，复生作物归入首次可种季节并注明）。"
        "每种作物一行，列：中文名（英文）、种子价、生长天数、单次收获卖价、是否复生及间隔天数。"
        "每种作物附「日均利润」= 收获卖价 / 生长天数（复生的用 卖价/间隔天数，标注*）。"
        "每季末尾挑出该季性价比前 3 的作物各用一句话说明为什么值得种。"
        + FOOTER,
    ),
    "fish.json": (
        "鱼况速查.md",
        HEADER
        + "主题是钓鱼时间表。按地点分节（海洋/河流/山区湖/森林池塘/下水道/特殊），地点自由归纳但别丢失信息。"
        "每种鱼一行：中文名（英文）、出现季节、时间、天气偏好、钓鱼难度（数字）。"
        "另外单列一节「高价值鱼 TOP10」按难度和价值常识挑出难钓/值钱的，标注钓它需要什么条件。"
        + FOOTER,
    ),
    "villagers.json": (
        "村民生日.md",
        HEADER
        + "主题是村民生日与送礼速查。先按四季分节、节内按日期排序，做一个生日日历"
        "（每行：季节 日号 名字（英文）——住处）。然后一节「送礼速查」：每人一行列名字、生日、"
        "最爱的东西（最多 5 个，挑最容易搞到的放前面）。"
        "这份表的用途：每天早上扫一眼今天/明天有没有生日，有就提前准备礼物。"
        + FOOTER,
    ),
}


def chat(prompt: str, ctx: ssl.SSLContext, retries: int = 3) -> str:
    body = json.dumps(
        {
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.3,
        }
    ).encode()
    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(
            API_URL,
            data=body,
            headers={
                "Authorization": "Bearer " + API_KEY,
                "Content-Type": "application/json",
                "User-Agent": "stardew-watch/1.0",
            },
        )
        try:
            resp = json.load(urllib.request.urlopen(req, context=ctx, timeout=300))
            content = resp["choices"][0]["message"].get("content") or ""
            if content.strip():
                return content.strip()
            last_err = "empty content (reasoning ate the budget?)"
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}: {e.read()[:200]!r}"
        except Exception as e:  # noqa: BLE001
            last_err = repr(e)
        print(f"  attempt {attempt + 1} failed: {last_err}", file=sys.stderr)
    raise SystemExit(f"chat failed after {retries} tries: {last_err}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="dir with crops/fish/villagers.json")
    ap.add_argument("--out", required=True, help="dir for generated .md files")
    ap.add_argument("--only", help="only compile this json name, e.g. crops.json")
    args = ap.parse_args()

    ctx = ssl.create_default_context(cafile=CA_FILE) if CA_FILE and os.path.isfile(CA_FILE) else None
    os.makedirs(args.out, exist_ok=True)
    for src_name, (out_name, prompt) in TASKS.items():
        if args.only and src_name != args.only:
            continue
        path = os.path.join(args.src, src_name)
        if not os.path.exists(path):
            print(f"skip {src_name}: not found")
            continue
        data = json.load(open(path, encoding="utf-8"))
        print(f"compiling {src_name} ({len(data)} records) -> {out_name} ...")
        md = chat(prompt + "\n\nJSON 数据：\n" + json.dumps(data, ensure_ascii=False), ctx)
        out = os.path.join(args.out, out_name)
        with open(out, "w", encoding="utf-8") as f:
            f.write(md if md.endswith("\n") else md + "\n")
        print(f"  wrote {out} ({len(md)} chars)")


if __name__ == "__main__":
    main()
