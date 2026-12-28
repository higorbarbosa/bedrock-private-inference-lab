# VaultBridge worker

[English guide](../README.md) · [Guia em português](../README.pt-BR.md)

Run from the repository root in AWS CloudShell (Python 3, boto3, Git, jq). Only use synthetic data. EC2 runs worker.py automatically with the Amazon Linux AWS CLI. Do not run the worker on your laptop.

```bash
python3 tests.py -v
python3 -u lab.py deploy
python3 -u lab.py inspect
python3 dashboard.py
python3 -u lab.py cleanup
```

Offline replay / Reprodução local (Python 3.9+)

```bash
python3 dashboard.py sample.json
```

Open / Abra vaultbridge.html.

```mermaid
flowchart LR
  CS[CloudShell] --> CF[CloudFormation]
  subgraph VPC
  CF --> EC2[EC2 · synthetic branch]
  EC2 -->|Aliases over TLS| VPCE[PrivateLink]
  end
  VPCE --> B[Bedrock]
  B -->|Reply| VPCE
  VPCE --> EC2
  EC2 -. Synthetic report .-> CS
```
