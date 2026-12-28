"""Run on an isolated Amazon Linux 2023 instance. Synthetic fixtures only."""

import json, re, socket, subprocess, time, os, base64, zlib

REGION = "us-east-1"
MODEL = "amazon.nova-micro-v1:0"
HOST = "bedrock-runtime." + REGION + ".amazonaws.com"
case = dict(
    name="Mariana Costa",
    cpf="000.000.000-00",
    account="123456-7",
    income=12500,
    requestedCredit=35000,
)
fields = {"name": "[PERSON_001]", "cpf": "[DOCUMENT_001]", "account": "[ACCOUNT_001]"}


def tokenize(row):
    if set(row) != set(case) or any(type(row[k]) != type(v) for k, v in case.items()):
        raise ValueError("schema")
    vault = {v: row[k] for k, v in fields.items()}
    return {**row, **fields}, vault


def validate(row, region, model):
    if region != REGION:
        raise ValueError("region")
    if model != MODEL:
        raise ValueError("model")
    if set(row) != set(case) or any(row[k] != v for k, v in fields.items()):
        raise ValueError("identity")
    if any(
        type(row[k]) != int or not 0 < row[k] < 1000000
        for k in ("income", "requestedCredit")
    ):
        raise ValueError("amount")


def restore(text, vault):
    if text.count("[PERSON_001]") != 1 or re.search(
        r"[\[\]]", text.replace("[PERSON_001]", "")
    ):
        raise ValueError("unexpected alias")
    return text.replace("[PERSON_001]", vault["[PERSON_001]"])


def run():
    start = time.monotonic()
    safe, vault = tokenize(case)
    validate(safe, REGION, MODEL)
    result = dict(tokenize_ms=round(1000 * (time.monotonic() - start), 3), masked=safe)
    for key, row, region in [
        ("raw", case, REGION),
        ("region", safe, "us-west-2"),
        ("extra", {**safe, "notes": "test"}, REGION),
    ]:
        try:
            validate(row, region, MODEL)
        except ValueError as e:
            result[key] = "Blocked locally / " + str(e)
        else:
            raise RuntimeError("Gate failed")
    ip = socket.gethostbyname(HOST)
    result["dns"] = ip
    if not ip.startswith("10.76.1."):
        raise RuntimeError("Unexpected DNS")
    prompt = (
        "Write exactly one factual sentence in English. Begin with [PERSON_001] and include requested credit and monthly income in BRL. Preserve the exact person placeholder. Omit document and account. No advice or decisions. "
        + json.dumps(safe)
    )
    result["prompt"] = prompt

    def call(model, endpoint):
        t = time.monotonic()
        p = subprocess.run(
            [
                "aws",
                "bedrock-runtime",
                "converse",
                "--region",
                REGION,
                "--endpoint-url",
                endpoint,
                "--model-id",
                model,
                "--messages",
                json.dumps([dict(role="user", content=[dict(text=prompt)])]),
                "--inference-config",
                '{"maxTokens":120,"temperature":0}',
                "--cli-connect-timeout",
                "3",
                "--output",
                "json",
            ],
            capture_output=True,
            text=True,
            timeout=40,
            env={
                **os.environ,
                "AWS_MAX_ATTEMPTS": "1",
                "AWS_EC2_METADATA_SERVICE_TIMEOUT": "4",
            },
        )
        ms = round((time.monotonic() - t) * 1000)
        if p.returncode:
            return dict(
                ms=ms,
                error=next(
                    (
                        s
                        for s in [
                            "AccessDeniedException",
                            "ValidationException",
                            "ThrottlingException",
                            "Could not connect",
                            "timed out",
                            "Invalid choice",
                            "Unable to locate credentials",
                        ]
                        if s in p.stderr
                    ),
                    re.sub(r"[0-9]{12}", "[account]", p.stderr.strip()[:350]),
                ),
            )
        r = json.loads(p.stdout)
        return dict(
            ms=ms,
            text=r["output"]["message"]["content"][0]["text"],
            usage=r["usage"],
            metrics=r["metrics"],
            stop=r["stopReason"],
        )

    try:
        socket.create_connection((ip, 444), timeout=2).close()
        result["offline"] = "Unexpected TCP connection"
    except OSError as e:
        result["offline"] = str(e)
    result["denied"] = call("amazon.nova-lite-v1:0", "https://" + HOST)
    result["live"] = call(MODEL, "https://" + HOST)
    if "text" in result["live"]:
        t = time.monotonic()
        try:
            result["final"] = restore(result["live"]["text"], vault)
        except ValueError:
            result["final"] = "Blocked / alias validation"
        result["restore_ms"] = round(1000 * (time.monotonic() - t), 3)
    return result


if __name__ == "__main__":
    print(
        "VBREPORT="
        + base64.b64encode(zlib.compress(json.dumps(run()).encode())).decode()
        + ";ENDVB"
    )
