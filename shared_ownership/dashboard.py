"""Read-only evaluation dashboard. Opening this page never calls a provider."""

import streamlit as st

from .evaluate import RUNS
from .metrics import issues, load_run, percent, score


def render():
    st.title("Evaluation")
    st.caption("Discover & Learn · Reserved educational questions · Saved results only")
    files = sorted(RUNS.glob("*.json"), reverse=True)
    if not files:
        st.info("No saved evaluations. The command below uses OpenRouter credits.")
        st.code("uv run --locked python -m shared_ownership.evaluate")
        return
    path = st.selectbox("Saved run (UTC)", files, format_func=lambda p: p.stem)
    try:
        reviewed = (path.parent.parent / "reviews" / path.name).exists()
        raw = reviewed and st.checkbox("Show original judge groupings instead of reviewed claims")
        run = load_run(path, checked=not raw)
        report = score(run)
    except (OSError, ValueError, KeyError, TypeError):
        st.error("Could not read this run. Check the saved JSON or select another run.")
        return
    data = run["cases"]
    st.caption(f"{run['generation']} · {run['index']['model']} · {len(data)} of "
               f"{run['expected_count']} questions · {run['phase']}")
    if not report["complete"]:
        st.warning("Incomplete run. Provisional figures exclude unreviewed claims and failed request timings.")
    if not run.get("verification"):
        st.warning("Raw judge groupings may combine several claims. Check atomicity before using this score.")
    metrics = report["metrics"]
    for column, name in zip(st.columns(4), ("Faithfulness", "Coverage", "Hit@5", "Valid citations")):
        row = metrics[name]
        column.metric(name, percent(row["percent"]))
        column.caption(f"{row['basis']} · Goal {row['target']}% · {row['status']}")
    st.write("Faithfulness counts supported claims across all substantive answers. "
             "A claim can be grounded even if the assistant should have declined the question.")
    st.caption(f"Judge-assisted review using {run['judge']}. "
               "The generator and judge share a model. Review the underlying evidence before relying on scores.")
    st.dataframe([{"Measure": name, "Result": percent(r["percent"]), "Basis": r["basis"],
                   "Goal": f"{r['target']}%" if r["target"] else "Report only", "Outcome": r["status"]}
                  for name, r in metrics.items()], hide_index=True)
    if report["p50"] is not None:
        st.caption(f"Response time · Median {report['p50']/1000:.2f} s · P95 {report['p95']/1000:.2f} s "
                   "· Includes local clarification and excludes judging")
    if run.get("verification"):
        st.subheader("Evidence review")
        st.caption(run["method"])
        for note in run["verification"]:
            st.text(note)
    st.subheader("Inspect a question")
    flagged = [row for row in data if issues(row)]
    st.caption(f"{len(flagged)} questions flagged for retrieval, response or evidence issues.")
    options = flagged if st.checkbox("Only flagged questions") else data
    if not options:
        st.info("No matching questions.")
        return
    row = st.selectbox("Question", options, format_func=lambda r: f"{r['id']} · {r['question']}")
    if issues(row):
        st.warning(" · ".join(issues(row)))
    st.text(f"Expected {row['expected_behavior']} · Observed {row['status']} · {row['latency_ms']} ms")
    st.text("Expected evidence · " + (", ".join(row["expected_card_ids"]) or "None required"))
    st.text("Retrieved in rank order · " + (" → ".join(row["ranked_ids"]) or "No retrieval"))
    st.text("Expected points · " + " · ".join(row["expected_key_points"]))
    st.markdown("**Assistant response**")
    st.text(row["answer"] or "No answer recorded")
    if row["review"]:
        st.markdown("**Atomic claims**")
        for c in row["review"]["claims"]:
            label = ", ".join(c["support"]) or "Unsupported"
            st.text(f"{c['statement']} · {c['claim']}\n{label} — {c['reason']}")
        st.markdown("**Citation checks**")
        for c in row["review"]["citations"]:
            label = "Valid" if c["valid"] else "Invalid"
            st.text(f"{c['statement']} · {c['card_id']} · {label} — {c['reason']}")
    for rank, key in enumerate(row["ranked_ids"], 1):
        with st.expander(f"{rank}. {key} · Retrieved passage"):
            st.text(row["evidence"][key])
    with st.expander("Configuration and prompts"):
        st.json({k: v for k, v in run.items() if k != "cases"})
    st.download_button("Download raw run JSON", path.read_bytes(), file_name=path.name,
                       mime="application/json")
    if reviewed:
        st.download_button("Download claim review", (path.parent.parent / "reviews" / path.name).read_bytes(),
                           file_name="review-" + path.name, mime="application/json")
