"""Generate a self-contained, offline replay. Never use production records."""

import json, pathlib, sys, html

p = pathlib.Path
r = json.loads(p(sys.argv[1] if len(sys.argv) > 1 else "result.json").read_text())
live = r["live"]
if "text" not in live:
    raise SystemExit(
        "No model text. Check live.error in result.json and clean up the stack."
    )


def card(section, title, lead, label, value, detail, note):
    pages.append(
        [
            section,
            title,
            lead,
            label,
            value if isinstance(value, str) else json.dumps(value, indent=2),
            detail,
            note,
        ]
    )


pages = []
c = card
c(
    "Intake",
    "Review a credit request",
    "A branch specialist needs a factual summary before opening the file.",
    "Synthetic application",
    dict(
        name="Mariana Costa",
        cpf="000.000.000-00",
        account="123456-7",
        income=12500,
        requestedCredit=35000,
    ),
    "Scope",
    "The model summarizes amounts. It does not decide eligibility. All values are synthetic.",
)
c(
    "Intake",
    "Check the field contract",
    "The gate accepts five typed fields. Extra free text can bring identifiers back into the request.",
    "Allowed record",
    {
        "name": "string → alias",
        "cpf": "string → alias",
        "account": "string → alias",
        "income": "integer · BRL",
        "requestedCredit": "integer · BRL",
    },
    "Strict schema",
    "The input is structured. This gate cannot detect personal data in arbitrary documents.",
)
c(
    "Intake",
    "Tokenize the record",
    "The worker keeps the alias map in memory for this request.",
    "Validated object",
    r["masked"],
    "What crosses the boundary?",
    f"Only aliases and two amounts enter the template. Local preparation and validation took {r['tokenize_ms']} ms.",
)
c(
    "Intake",
    "Inspect the exact prompt",
    "Review the text sent with Converse before interpreting the answer.",
    "Converse · user message",
    r["prompt"],
    "Residual risk",
    "Amounts are still visible. A combination of attributes could identify someone even without a name.",
)
c(
    "Network",
    "Inspect the branch host",
    "A single EC2 instance represents the branch in this isolated exercise.",
    "EC2 · network configuration",
    {k: r[k] for k in ["instance", "privateIp", "publicIp"]},
    "No public IPv4",
    "A private address alone cannot prove isolation. Check the routing table next.",
)
c(
    "Network",
    "Follow the subnet route",
    "The stack creates one VPC with its main route table.",
    "Destination CIDRs",
    r["routes"],
    "Local traffic only",
    "Look for 0.0.0.0/0. A NAT or internet route would change the test.",
)
c(
    "Network",
    "Locate the runtime endpoint",
    "The runtime service carries model requests.",
    "Interface endpoint",
    {k: r[k] for k in ["service", "endpoint", "state", "privateDns", "address"]},
    "PrivateLink",
    "Private DNS lets the application use the standard regional service name.",
)
c(
    "Network",
    "Match DNS to the interface",
    "Compare the address returned inside the worker with the interface reported by EC2.",
    "Regional DNS lookup",
    {
        "hostname": "bedrock-runtime.us-east-1.amazonaws.com",
        "resolved": r["dns"],
        "interface": r["address"],
        "match": r["dns"] == r["address"],
    },
    "Two independent observations",
    "The caller role also limits InvokeModel to this endpoint and Region.",
)
for k, title, lead, note in [
    (
        "raw",
        "Reject a raw record",
        "Submit the original fixture without substituting its identity fields.",
        "The gate expects the exact alias in each identity slot.",
    ),
    (
        "extra",
        "Block an unexpected field",
        "Add a notes field to an otherwise valid record.",
        "Unknown fields fail closed even when the extra value looks harmless.",
    ),
    (
        "region",
        "Keep inference regional",
        "Ask the application to use us-west-2.",
        "The local check runs first. This test does not exercise an IAM denial in another Region.",
    ),
]:
    c(
        "Controls",
        title,
        lead,
        "Application gate",
        {"test": k, "result": r[k], "stage": "before network I/O"},
        "Why it stopped",
        note,
    )
c(
    "Controls",
    "Test a blocked connection",
    "The probe addresses the same private hostname on TCP 444.",
    "Network probe",
    r["offline"],
    "No fallback",
    "The security groups allow 443 only. This is a connectivity fault injection, not a service outage.",
)
c(
    "Controls",
    "Try a second model",
    "A dedicated negative probe bypasses the local model check and requests Nova Lite.",
    "Runtime response",
    r["denied"],
    "Authorization",
    "Both the endpoint policy and the worker role restrict access to Nova Micro. This result alone cannot identify which policy stopped the call.",
)
c(
    "Inference",
    "Read the model response",
    "Inspect the output before restoring any identity.",
    "Nova Micro · raw output",
    live["text"],
    "Completion",
    live["stop"]
    + " describes why generation ended. Compare the amounts with the source before accepting the summary.",
)
c(
    "Inference",
    "Verify usage",
    "Input and output tokens are separate billing dimensions.",
    "Converse · usage",
    live["usage"],
    "One successful request",
    "The service reports usage for this response. This panel does not include the cost of infrastructure.",
)
c(
    "Inference",
    "Separate the timings",
    "The CLI measurement includes process startup, signing and the network round trip.",
    "Recorded durations · ms",
    {
        "local preparation": r["tokenize_ms"],
        "CLI wall clock": live["ms"],
        "service metrics": live["metrics"],
        "name restoration": r["restore_ms"],
    },
    "Nested measurements",
    "Service latency is part of the CLI interval. Do not add them together or interpret the difference as pure network time.",
)
c(
    "Return",
    "Restore only the name",
    "The output contract requires one person alias. Unrecognized bracketed aliases stop the substitution.",
    "Branch summary",
    r["final"],
    "Purpose limitation",
    "The analyst needs the name. The account and document identifiers stay out of the summary.",
)
c(
    "Return",
    "Compare both versions",
    "Read both sentences and check that the amounts are unchanged.",
    "Before and after",
    live["text"] + "\n\n→  " + r["final"],
    "Review",
    "Check currency, requested credit and income. A successful API call cannot establish factual accuracy.",
)
c(
    "Return",
    "Audit the outgoing prompt",
    "Search the captured user message for the three literal fixture values.",
    "Literal match check",
    {
        k: ("FOUND" if v in r["prompt"] else "Absent")
        for k, v in [
            ("Name", "Mariana Costa"),
            ("CPF", "000.000.000-00"),
            ("Account", "123456-7"),
        ]
    },
    "Scope of this audit",
    "This checks one prompt only. The local report includes the restored name. Do not use this training export for real data.",
)
c(
    "Return",
    "Close the exercise",
    "Keep the synthetic evidence and remove the temporary infrastructure.",
    "Stack directory",
    "python3 lab.py cleanup",
    "Verify deletion",
    "Wait for DELETE_COMPLETE. Stopping the instance alone leaves the interface endpoint and storage billable.",
)
doc = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>VaultBridge · Request inspector</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f1f5f8;color:#102c40;font:20px -apple-system,BlinkMacSystemFont,Arial}header,footer,nav,.row{display:flex;align-items:center;justify-content:space-between}header{background:#102c40;color:white;padding:24px 5%;font-size:27px}header b{color:#6ce1cf}small,label,footer{font-size:16px;letter-spacing:1.1px;font-weight:600}main{max-width:1520px;width:90%;margin:34px auto}nav{gap:10px}button{cursor:pointer;border:0;border-radius:8px;padding:15px 23px;font:600 18px Arial;color:#1d4755;background:#e0e9ef}nav button{flex:1}button.on{background:#006d68;color:white}button:disabled{opacity:.42;cursor:default}h1{font-size:45px;margin:35px 0 10px;letter-spacing:-1px}p{margin:0;line-height:1.55;color:#435e70;font-size:22px}.row{align-items:stretch;gap:24px;margin:30px 0}article,aside{border-radius:14px;padding:32px;border:1px solid #d5e0e6;background:white}article{width:66%;min-height:405px}aside{width:34%;background:#e1f3ef;border-color:#c1e3da}label{color:#006964;text-transform:uppercase}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:21px/1.55 Menlo,monospace;margin:24px 0 0}aside p{margin-top:20px}footer{border-top:1px solid #cedae0;padding-top:22px}progress{width:28%;accent-color:#087c75}@media(max-width:850px){.row,nav,header{display:block}article,aside{width:100%}small{display:block}pre{font-size:16px}button{padding:10px}}</style>
<header><strong><b>◈</b> VaultBridge</strong><small>REQUEST INSPECTOR　 /　 SYNTHETIC REPLAY　 ·　 us-east-1</small></header><main><nav></nav><h1></h1><p></p><div class=row><article><label></label><pre></pre></article><aside><label></label><p></p></aside></div><footer><span></span><progress></progress><div><button id=back>← Back</button> <button class=on id=next>Next →</button></div></footer></main><script>
const data=DATASET,q=s=>document.querySelector(s)
let i=0
function show(n){i=Math.min(data.length-1,Math.max(0,n||0));let [group,...items]=data[i];['h1','main>p','article label','pre','aside label','aside p'].forEach((s,k)=>q(s).textContent=items[k]);q('nav').replaceChildren();for(let x of new Set(data.map(d=>d[0]))){let b=document.createElement('button');b.textContent=x;b.className=x===group?'on':'';b.onclick=()=>show(data.findIndex(d=>d[0]===x));q('nav').append(b)}q('span').textContent='STEP  '+(i+1)+'  /  '+data.length;q('progress').max=data.length;q('progress').value=i+1;q('#back').disabled=!i;q('#next').disabled=i===data.length-1;document.title='VaultBridge '+(i+1)+' · '+items[0]}
q('#back').onclick=()=>show(i-1);q('#next').onclick=()=>show(i+1);show(parseInt(location.hash.slice(1))-1)
</script></html>"""
p("vaultbridge.html").write_text(
    doc.replace("DATASET", json.dumps(pages).replace("<", r"\u003c"))
)
