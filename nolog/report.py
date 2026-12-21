def format_text_report(result: dict) -> str:
    lines = [
        f"ROOT: {result['root']}",
        f"FAULT: {result['fault']}",
        f"CHAIN: {' > '.join(result['chain']) if result['chain'] else 'none'}",
        f"EVIDENCE: {' '.join(result['evidence']) if result['evidence'] else 'none'}",
        f"CONFIDENCE: {result['confidence']} (heuristic score, not probability)",
        f"SEVERITY: {result['severity']}",
        f"SUMMARY: {result['summary']}",
        "FIX:",
    ]
    for idx, step in enumerate(result.get("fix", []), start=1):
        lines.append(f"  {idx}. {step}")
    if not result.get("fix"):
        lines.append("  none")

    lines.append("TOP CANDIDATES:")
    for c in result.get("candidates", [])[:3]:
        lines.append(f"  - {c['service']}:{c['fault']} (score={c['score']})")

    if result.get("warnings"):
        lines.append("EARLY WARNINGS:")
        for w in result["warnings"]:
            lines.append(f"  - {w}")

    if result.get("evidence_weak"):
        lines.append("NOTE: Evidence check marked cited lines as weak.")

    return "\n".join(lines)


def format_markdown_report(result: dict) -> str:
    chain_str = " > ".join(result["chain"]) if result["chain"] else "none"
    ev_str = ", ".join(result["evidence"]) if result["evidence"] else "none"
    md = [
        f"# Incident Report: {result['fault']}",
        "",
        f"- **Root Service:** `{result['root']}`",
        f"- **Fault:** `{result['fault']}`",
        f"- **Causal Chain:** `{chain_str}`",
        f"- **Evidence Lines:** `{ev_str}`",
        f"- **Confidence (heuristic):** `{result['confidence']}`",
        f"- **Severity:** `{result['severity']}`",
        "",
        "## Summary",
        result["summary"],
        "",
        "## Suggested Fix",
    ]
    for idx, step in enumerate(result.get("fix", []), start=1):
        md.append(f"{idx}. {step}")
    if result.get("warnings"):
        md.extend(["", "## Early Warnings"])
        for w in result["warnings"]:
            md.append(f"- {w}")
    return "\n".join(md)
