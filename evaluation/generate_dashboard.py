"""Generate a self-contained results dashboard (dashboard.html) from the evaluation
JSON files. Static HTML + embedded data, no server needed — open it directly in a
browser, or have the companion site (Huma) embed/iframe it later. Run after any
evaluation script to refresh the numbers it shows:

    python generate_dashboard.py
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main() -> None:
    retrieval = load("retrieval_results.json")
    explanation = load("explanation_results.json")
    field_records = load("field_records.json")

    best_method = max(retrieval, key=lambda r: r["recall@5"])

    retrieval_rows = "".join(
        f"""<tr>
          <td>{r['method']}</td>
          <td>{r['recall@3']:.0%}</td>
          <td>{r['recall@5']:.0%}</td>
          <td>{r['mrr']:.2f}</td>
          <td>{r['ndcg@5']:.2f}</td>
          <td>{r['median_latency_ms']:.0f} ms</td>
        </tr>"""
        for r in retrieval
    )

    exp_summary = explanation["summary"]
    baseline = exp_summary["baseline_no_retrieval"]

    fields = field_records["fields"]
    n_fields = len(fields)
    status_counts = {"Supported": 0, "Partly": 0, "Not documented": 0}
    for f in fields:
        status_counts[f["coverage_status"]] += 1
    tabs = sorted({f["tab"] for f in fields})
    tab_rows = ""
    for tab in tabs:
        tab_fields = [f for f in fields if f["tab"] == tab]
        supported = sum(1 for f in tab_fields if f["coverage_status"] == "Supported")
        confirmed = sum(1 for f in tab_fields if f["dom_confirmed"])
        tab_rows += f"""<tr>
          <td>{tab}</td>
          <td>{len(tab_fields)}</td>
          <td>{supported / len(tab_fields):.0%}</td>
          <td>{confirmed}/{len(tab_fields)}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FormSaathi — AI Evaluation Dashboard</title>
<style>
  :root {{
    --bg: #0f1419; --panel: #161c24; --border: #262f3a; --text: #e6edf3;
    --muted: #8b98a5; --accent: #4f9cf9; --good: #3fb950; --warn: #d29922; --bad: #f85149;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 2.5rem; background: var(--bg); color: var(--text);
    font-family: -apple-system, 'Segoe UI', Roboto, sans-serif; line-height: 1.5;
  }}
  h1 {{ font-size: 1.6rem; margin-bottom: 0.1rem; }}
  .subtitle {{ color: var(--muted); margin-bottom: 2rem; font-size: 0.95rem; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1rem; margin-bottom: 2rem; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
    padding: 1.1rem 1.3rem;
  }}
  .card .label {{ color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; }}
  .card .value {{ font-size: 1.9rem; font-weight: 600; margin-top: 0.25rem; }}
  .card .delta {{ font-size: 0.82rem; margin-top: 0.3rem; }}
  .good {{ color: var(--good); }} .warn {{ color: var(--warn); }} .bad {{ color: var(--bad); }}
  section {{ margin-bottom: 2.5rem; }}
  section h2 {{ font-size: 1.1rem; border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; margin-bottom: 1rem; }}
  table {{ width: 100%; border-collapse: collapse; background: var(--panel); border-radius: 10px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 0.6rem 0.9rem; border-bottom: 1px solid var(--border); font-size: 0.92rem; }}
  th {{ color: var(--muted); font-weight: 500; font-size: 0.8rem; text-transform: uppercase; }}
  tr:last-child td {{ border-bottom: none; }}
  .best {{ color: var(--accent); font-weight: 600; }}
  .bar-row {{ display: flex; align-items: center; gap: 0.8rem; margin-bottom: 0.6rem; }}
  .bar-label {{ width: 150px; font-size: 0.85rem; color: var(--muted); flex-shrink: 0; }}
  .bar-track {{ flex: 1; background: var(--border); border-radius: 6px; height: 20px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 6px; }}
  .bar-value {{ width: 50px; text-align: right; font-size: 0.85rem; }}
  footer {{ color: var(--muted); font-size: 0.8rem; margin-top: 3rem; }}
</style>
</head>
<body>

<h1>FormSaathi — AI Evaluation Dashboard</h1>
<p class="subtitle">HEC Degree Attestation RAG pipeline: retrieval, explanation writer, and knowledge-base coverage</p>

<div class="grid">
  <div class="card">
    <div class="label">Explanation status accuracy</div>
    <div class="value good">{exp_summary['status_accuracy']:.1%}</div>
    <div class="delta">vs {baseline['status_accuracy']:.1%} no-retrieval baseline</div>
  </div>
  <div class="card">
    <div class="label">Hallucination rate</div>
    <div class="value good">{exp_summary['hallucination_rate']:.1%}</div>
    <div class="delta">vs {baseline['hallucination_rate']:.1%} no-retrieval baseline</div>
  </div>
  <div class="card">
    <div class="label">Citation precision</div>
    <div class="value">{exp_summary['mean_citation_precision']:.1%}</div>
    <div class="delta">mean, on Supported items</div>
  </div>
  <div class="card">
    <div class="label">Knowledge-base coverage</div>
    <div class="value">{status_counts['Supported'] / n_fields:.0%}</div>
    <div class="delta">{n_fields} fields recorded, {status_counts['Supported']} fully supported</div>
  </div>
</div>

<section>
  <h2>Retrieval: keyword vs vector vs hybrid (38-question test set)</h2>
  <table>
    <thead><tr><th>Method</th><th>Recall@3</th><th>Recall@5</th><th>MRR</th><th>nDCG@5</th><th>Median latency</th></tr></thead>
    <tbody>{retrieval_rows}</tbody>
  </table>
  <p style="color:var(--muted); font-size:0.85rem; margin-top:0.8rem;">
    {best_method['method']} is the strongest single method here (recall@5 {best_method['recall@5']:.0%}); see
    README.md and error_analysis.md for why hybrid under-performs it on this test set.
  </p>
</section>

<section>
  <h2>Explanation writer: RAG vs no-retrieval baseline (48-question test set)</h2>
  <div class="bar-row">
    <div class="bar-label">RAG accuracy</div>
    <div class="bar-track"><div class="bar-fill" style="width:{exp_summary['status_accuracy']*100:.0f}%; background:var(--good);"></div></div>
    <div class="bar-value">{exp_summary['status_accuracy']:.0%}</div>
  </div>
  <div class="bar-row">
    <div class="bar-label">Baseline accuracy</div>
    <div class="bar-track"><div class="bar-fill" style="width:{baseline['status_accuracy']*100:.0f}%; background:var(--warn);"></div></div>
    <div class="bar-value">{baseline['status_accuracy']:.0%}</div>
  </div>
  <div class="bar-row">
    <div class="bar-label">RAG hallucination</div>
    <div class="bar-track"><div class="bar-fill" style="width:{exp_summary['hallucination_rate']*100:.0f}%; background:var(--good);"></div></div>
    <div class="bar-value">{exp_summary['hallucination_rate']:.0%}</div>
  </div>
  <div class="bar-row">
    <div class="bar-label">Baseline hallucination</div>
    <div class="bar-track"><div class="bar-fill" style="width:{baseline['hallucination_rate']*100:.0f}%; background:var(--bad);"></div></div>
    <div class="bar-value">{baseline['hallucination_rate']:.0%}</div>
  </div>
</section>

<section>
  <h2>Field records &amp; coverage matrix ({n_fields} fields across {len(tabs)} tabs)</h2>
  <table>
    <thead><tr><th>Tab</th><th>Fields</th><th>% Supported</th><th>DOM-confirmed</th></tr></thead>
    <tbody>{tab_rows}</tbody>
  </table>
</section>

<footer>
  Generated from evaluation/retrieval_results.json, explanation_results.json and field_records.json.
  Re-run <code>python generate_dashboard.py</code> after any evaluation re-run to refresh these numbers.
</footer>

</body>
</html>
"""
    out_path = HERE / "dashboard.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[ok] wrote {out_path}")


if __name__ == "__main__":
    main()
