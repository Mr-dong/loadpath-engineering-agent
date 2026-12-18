"""Create figures and a comparison table from completed PLE results.json files.

Usage: python figures/plot_results.py --run 30=runA/results.json \
  --run 90=runB/results.json --labels failures.json --out figures/generated
Optional --prices prices.json maps model names to input/output/cached USD per million tokens.
Labels map task IDs to {"category": "...", "evidence": "..."} for scores below --pass-score.
"""
import argparse
import collections
import csv
import html
import json
from pathlib import Path


def esc(s):
    return html.escape(str(s), quote=True)


def load_run(spec, prices):
    budget, path = spec.split("=", 1)
    obj = json.loads(Path(path).read_text())
    tasks = obj["tasks"]
    if not obj.get("complete") or len(tasks) != 29 or any(not t.get("measured") for t in tasks):
        raise ValueError(f"{path}: need all 29 measured dev tasks")
    ids = [t["id"] for t in tasks]
    if len(set(ids)) != 29:
        raise ValueError("Duplicate task IDs")
    model = obj.get("model", "unknown")
    if any(not t.get("tokens") for t in tasks):
        raise ValueError(f"{path}: missing token usage")
    tokens = sum(t["tokens"].get("input", 0) + t["tokens"].get("output", 0) for t in tasks)
    if prices:
        p = prices[model]
        cost = 0
        for t in tasks:
            v = t["tokens"]
            cached = v.get("cache", 0)
            incoming = v.get("input", 0)
            cost += (max(0, incoming-cached)*p["input"] + cached*p.get("cached", p["input"])
                     + v.get("output", 0)*p["output"]) / 1e6
        x = cost / len(tasks)
    else:
        x = tokens / len(tasks)
    return {"budget": budget, "model": model, "x": x, "score": sum(t["score"] for t in tasks)/29,
            "tokens": tokens, "tasks": tasks, "judge": obj.get("judge_model", "unknown")}


def svg(path, w, h, parts):
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
                    '<rect width="100%" height="100%" fill="#f5f8fa"/>'
                    '<g font-family="Arial,sans-serif" fill="#193445">' + "".join(parts) + '</g></svg>')


def text(x, y, s, size=15, anchor="start", color="#193445"):
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}">{esc(s)}</text>'


def line(x, y, xx, yy, color="#b6c8d1"):
    return f'<path d="M{x} {y}L{xx} {yy}" stroke="{color}" stroke-width="1.5" fill="none"/>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--pass-score", type=float, default=0.8)
    ap.add_argument("--prices")
    ap.add_argument("--out", default="figures/generated")
    a = ap.parse_args()
    prices = json.loads(Path(a.prices).read_text()) if a.prices else None
    runs = [load_run(s, prices) for s in a.run]
    if len(runs) < 2:
        raise ValueError("Provide at least two budget runs for the score-cost plot")
    labels = json.loads(Path(a.labels).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    xmax = max(r["x"] for r in runs) * 1.15 or 1
    parts = [text(28, 38, "Dev score vs. compute cost", 24)]
    for i in range(6):
        y = 330-i*52
        parts += [line(82,y,690,y), text(68,y+5,f"{i/5:.1f}",13,"end")]
    parts += [line(82,70,82,330), line(82,330,690,330)]
    for i in range(5):
        x = 82+i*152
        val = xmax*i/4
        parts.append(text(x,350,f"{val:.3g}",12,"middle"))
    colors = ["#087e8b","#b56a20","#7655a3","#3463a5"]
    for i,r in enumerate(runs):
        x,y = 82+608*r["x"]/xmax, 330-260*r["score"]
        c = colors[i%len(colors)]
        parts += [f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="{c}"/>',
                  text(x+8,y-8,r["budget"],12,color=c)]
    parts += [text(385,384,"Mean USD / task" if prices else "Mean input + output tokens / task",15,"middle")]
    for i,r in enumerate(runs):
        parts.append(text(28,412+20*i,f'{r["model"]} · budget {r["budget"]} · score {r["score"]:.3f}',13,color=colors[i%4]))
    svg(out/"score-cost.svg",720,435+20*len(runs),parts)
    last = runs[-1]
    counts = collections.Counter()
    for t in last["tasks"]:
        if t["score"] >= a.pass_score:
            counts["At or above threshold"] += 1
        else:
            label = labels.get(t["id"], {})
            if not label.get("category") or not label.get("evidence"):
                raise ValueError("Missing evidence label for " + t["id"])
            counts[label["category"]] += 1
    parts = [text(28,38,"Dev task outcomes",24),
             text(28,62,f'Final run · threshold {a.pass_score:.2f} · n=29',14)]
    for i,(name,count) in enumerate(counts.most_common()):
        y=95+i*36
        parts += [text(28,y+16,name,14), f'<rect x="285" y="{y}" width="{count*12}" height="21" rx="3" fill="#087e8b"/>',
                  text(295+count*12,y+16,count,14)]
    svg(out/"failure-breakdown.svg",740,120+36*len(counts),parts)
    with (out/"comparison.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["model","budget","judge","mean_score","mean_tokens","mean_usd" if prices else "cost_proxy_tokens"])
        for r in runs:
            w.writerow([r["model"],r["budget"],r["judge"],r["score"],r["tokens"]/29,r["x"]])


if __name__ == "__main__":
    main()
