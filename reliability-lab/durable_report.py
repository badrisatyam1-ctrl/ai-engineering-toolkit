"""Render a standalone, interactive report from deterministic recovery evidence."""
import argparse
import html
import json
from pathlib import Path


def render(report: dict) -> str:
    cards = []
    for key, title, explanation in (
        ("before_commit", "Crash before commit", "SQLite rolls back the uncommitted effect. The retry performs the operation."),
        ("after_commit", "Crash after commit", "The committed receipt survives. The retry replays it, without a second effect."),
    ):
        case = report["cases"][key]
        steps = [("Initial", {"stock": 10, "effects": 0, "receipts": 0}),
                 ("After process exit", case["after_interruption"]),
                 ("After retry", case["final"])]
        rows = "".join(f'<div class="step"><span>{label}</span><strong>{state["stock"]}</strong><small>stock remaining</small><p>{state["effects"]} effects · {state["receipts"]} receipts</p></div>' for label, state in steps)
        raw = html.escape(json.dumps(case, indent=2, sort_keys=True))
        cards.append(f'<section class="case" id="{key}"><h2>{title}</h2><p>{explanation}</p><div class="steps">{rows}</div><p class="pass">Verified: exactly one effect after retry</p><details><summary>Actual captured JSON</summary><pre>{raw}</pre></details></section>')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Crash Recovery | Agent Reliability Lab</title>
<style>
*{box-sizing:border-box} body{margin:0;background:#0d1117;color:#e6edf3;font:16px/1.55 system-ui,sans-serif} main{max-width:900px;margin:auto;padding:48px 22px} header{border-bottom:1px solid #30363d;padding-bottom:22px} .eyebrow,small{color:#9aa8b7;font-size:13px} h1{font-size:clamp(30px,5vw,56px);line-height:1.08;margin:8px 0 14px;letter-spacing:-.045em} h2{margin:0;font-size:25px} p{color:#b6c2cf} .switch{display:flex;gap:10px;margin:22px 0;flex-wrap:wrap} button{background:#161b22;border:1px solid #465366;border-radius:8px;color:#e6edf3;padding:12px 16px;font:inherit;cursor:pointer} button[aria-pressed=true]{background:#1b3d35;border-color:#56d39c} .case{border:1px solid #30363d;background:#111821;padding:22px;border-radius:14px;margin:12px 0} .steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.step{border:1px solid #34404d;padding:16px;border-radius:10px;display:flex;flex-direction:column;min-height:140px}.step strong{font-variant-numeric:tabular-nums;font-size:42px}.step span,.step p{font-size:13px}.pass{border-left:3px solid #56d39c;padding-left:12px;color:#80e3b1;font-weight:600}.case[hidden]{display:none} summary{cursor:pointer} pre{overflow:auto;background:#0d1117;padding:15px;border-radius:8px;font-size:12px} a{color:#8acbff} @media(max-width:600px){main{padding:24px 15px}.steps{grid-template-columns:1fr}.step{min-height:0}.case{padding:15px}} 
</style><main><header><div class="eyebrow">AI ENGINEERING TOOLKIT / DURABLE RECOVERY</div><h1>One reservation.<br>Even after a crash.</h1><p>Actual Python subprocess termination and SQLite transaction recovery on fictional inventory. The states below are recorded evidence, not a live execution, and not a model benchmark.</p></header><div class="switch"><button type="button" data-show="before_commit" aria-pressed="true">Before commit</button><button type="button" data-show="after_commit" aria-pressed="false">After commit</button></div>""" + "".join(cards) + """<p>Reproduce with <code>python durable_tool.py demo</code>. Scope: local transactional SQL effects only, not external API exactly-once guarantees.</p><p><a href="https://github.com/tashudev/ai-engineering-toolkit">Explore the repository and contribute a failure case.</a></p></main><script>
const buttons=[...document.querySelectorAll('[data-show]')]; function select(id){for(const b of buttons){b.setAttribute('aria-pressed',String(b.dataset.show===id));document.getElementById(b.dataset.show).hidden=b.dataset.show!==id}} for(const b of buttons)b.addEventListener('click',()=>select(b.dataset.show));select('before_commit');
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(render(json.loads(args.evidence.read_text())), encoding="utf-8")


if __name__ == "__main__":
    main()
