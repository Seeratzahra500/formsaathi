"""Draw the paper's two figures into paper/overleaf/figures/ (architecture diagram and the retrieval comparison).

    python3 paper/make_figures.py

The retrieval chart is read from evaluation/retrieval_results.json, matching methods by name.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper/overleaf/figures"

# ---------- Figure 1: architecture
fig, ax = plt.subplots(figsize=(7.2, 3.8)); ax.set_xlim(0, 100); ax.set_ylim(0, 55); ax.axis("off")
def box(x, y, w, h, text, fc, fs=6.8, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.2", fc=fc, ec="#333", lw=0.9))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else "normal", linespacing=1.3)
def arrow(a, b, text="", dx=0, dy=1.6, ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=8, lw=0.9, color="#333", linestyle=ls))
    if text: ax.text((a[0]+b[0])/2 + dx, (a[1]+b[1])/2 + dy, text, ha="center", fontsize=6, color="#333")
AI, DET, EXT = "#fde9c8", "#dbe9f6", "#e8e8e8"
box(1, 38, 20, 12, "Chrome extension\n(field detection,\nside panel)", DET)
box(1, 19, 20, 10, "Companion site\n(demo, dashboard)", DET)
box(28, 41, 29, 10, "FastAPI backend\n/explain  /match-field\n/rules  /checklist", DET, bold=True)
box(28, 29, 14, 8, "Response cache\n(version-keyed)", DET, fs=6.2)
box(43.5, 29, 13.5, 8, "Label matcher\nexact, then\nembedding", AI, fs=6.2)
box(28, 15, 29, 10, "Retrieval\ne5-small + pgvector\n(top passages for the label)", AI)
box(28, 1, 29, 10, "Explanation writer\ngrounded in the passages,\ncitation checks, Urdu,\n'AI busy' fallback", AI, fs=6.4)
box(67, 32, 20, 14, "Supabase Postgres\nform_chunks (vectors)\nexplain_cache\nexplain_logs", EXT)
box(67, 6, 20, 10, "Gemini API\n(hosted LLM)", EXT)
box(89, 14, 10.5, 22, "Offline:\ningest, OCR,\nchunk, embed;\nrule\ncompiler", EXT, fs=6)
arrow((21, 44), (28, 46.5), "label +\nsection", dy=1.2)
arrow((21, 24), (28, 43), ls="--")
arrow((38, 41), (36, 37)); arrow((48, 41), (50, 37))
arrow((35, 29), (38, 25), "miss", dx=-3.2, dy=0.3)
arrow((42.5, 15), (42.5, 11))
arrow((57, 6), (67, 10), dy=0); arrow((57, 20), (67, 34), dy=0); arrow((57, 36), (67, 39), dy=0)
arrow((89, 28), (87.2, 30), dy=0)
ax.text(1, 53.3, "Orange: AI components.  Blue: deterministic code.  Grey: external services and offline pipeline.", fontsize=6.2, color="#444")
fig.savefig(OUT / "architecture.png", dpi=220, bbox_inches="tight"); plt.close(fig)

# ---------- Figure 2: retrieval comparison
ret = json.loads((ROOT / "evaluation/retrieval_results.json").read_text(encoding="utf-8"))
pick = lambda p: next(r for r in ret if r["method"].lower().startswith(p))
series = [("keyword", "keyword", "#b8b8b8"), ("vector", "vector (chosen)", "#d98a2b"), ("hybrid", "hybrid (RRF)", "#8aa9c9")]
metrics = [("recall@3", "Recall@3"), ("recall@5", "Recall@5"), ("mrr", "MRR"), ("ndcg@5", "nDCG@5")]
fig, ax = plt.subplots(figsize=(3.4, 2.2))
for i, (p, label, c) in enumerate(series):
    r = pick(p); ax.bar([j + (i-1)*0.26 for j in range(4)], [r[k] for k, _ in metrics], 0.26, label=label, color=c, edgecolor="#333", lw=0.4)
ax.set_xticks(range(4)); ax.set_xticklabels([m for _, m in metrics], fontsize=7); ax.set_ylim(0, 1); ax.tick_params(axis="y", labelsize=7)
ax.set_ylabel("score (62 questions)", fontsize=7); ax.legend(fontsize=6, frameon=False, loc="upper right"); ax.spines[["top", "right"]].set_visible(False)
fig.savefig(OUT / "retrieval.png", dpi=220, bbox_inches="tight"); plt.close(fig)
print("[ok] wrote", OUT / "architecture.png", "and", OUT / "retrieval.png")
