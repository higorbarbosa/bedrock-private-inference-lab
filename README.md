# Hands-on | Private inference with Amazon Bedrock, AWS PrivateLink and local PII tokenization

[Português (Brasil)](README.pt-BR.md) · **VaultBridge** · AIP-C01 · Task 2.3 · Skill 2.3.4

When summarizing a credit request, some details explain what the customer needs. Others simply identify the customer. How can we separate the two before sending any text to a model?

## Meet VaultBridge

VaultBridge helps a bank branch turn a credit request into an internal note. The model needs the details of the request, but it can write the summary without the customer’s name, tax ID or account number.

We’ll follow a fictional customer, Mariana Costa. A Python program replaces identifiers with aliases before calling Nova Micro. When the answer returns, the program restores only her name. Credit decisions are outside the exercise.

An EC2 instance stands in for the branch. You’ll inspect the actual message and interrupt the private connection to see what the network protects and what depends on the application.

#### Explore the project

📂 **bedrock-private-inference-lab/**<br>
├─ 📄 [`lab.py`](lab.py) — defines and deploys the stack<br>
├─ 📄 [`code/worker.py`](code/worker.py) — replaces personal data with aliases<br>
└─ 📄 [`tests.py`](tests.py) — checks the contract locally

☁️ **What will we create on AWS?**

Deployment starts with `lab.py deploy`. An EC2 instance simulates a branch inside an isolated VPC. An interface endpoint connects it to Bedrock and an IAM role authorizes inference.

**35–50 minutes · us-east-1 · independent lab.** For a local replay, download the repository and open [vaultbridge.html](vaultbridge.html) in your browser. Select **Next** to follow the recorded run. The page makes no network calls.


![Mariana requested BRL 35,000 and reported BRL 12,500 in monthly income.](images/shot1.png)

*Mariana requested BRL 35,000 and reported BRL 12,500 in monthly income.*

## Architecture · Private DNS and regional Bedrock inference

![VaultBridge · The private inference path and the separate synthetic report export.](architecture/flow-en.png)

*VaultBridge · The private inference path and the separate synthetic report export.*

1. **Deploy.** CloudShell runs [lab.py](lab.py). CloudFormation creates an isolated VPC, subnet, security groups, endpoint, instance role, profile and EC2 instance.
2. **Prepare.** EC2 user data starts [worker.py](code/worker.py) on Amazon Linux 2023. The instance simulates a branch. Each process builds its own alias map in memory. Predictable aliases work only for this single synthetic record.
3. **Connect.** Private DNS resolves the regional runtime name to a network interface in the subnet. Security groups permit TCP 443 from the worker to that interface.
4. **Invoke.** [Converse](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) requires bedrock:InvokeModel. Both policies allow the regional Nova Micro model. The role also requires this VPC endpoint and us-east-1. No cross-Region inference profile is used.
5. **Return.** The response follows the same TLS connection back. Only the person alias can be restored. Check both amounts manually.
6. **Inspect.** CloudShell retrieves the synthetic report via EC2 console output. This separate management path includes the restored name. Base64 and compression provide no confidentiality. Never use real records in this exercise.

## Prerequisites

- [ ] Sign in to an AWS sandbox. Select **US East (N. Virginia)** and check Amazon Bedrock → Model catalog → Nova Micro. Confirm regional access to `amazon.nova-micro-v1:0` and that model invocation logging settings are appropriate for synthetic tests.
- [ ] Review the template in lab.py with your administrator. You need CloudFormation stack operations, EC2/VPC resource creation, inspection and deletion, GetConsoleOutput, SSM public AMI parameter access, and permission to create, pass and remove the scoped IAM role and instance profile. Check quotas for one VPC, one interface endpoint and one t3.micro.
- [ ] Open standard [AWS CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/getting-started.html) from the console toolbar. Wait for the prompt. Use a fresh directory with internet access to GitHub. Keep the hidden stack file until deletion. No local CLI or SSH key required.

**Budget · December 2026.** Allow US$0–1 for a short single-AZ run under one hour with immediate cleanup. Estimate only. Check [PrivateLink](https://aws.amazon.com/privatelink/pricing/), [EC2](https://aws.amazon.com/ec2/pricing/on-demand/), [EBS](https://aws.amazon.com/ebs/pricing/) and [Bedrock](https://aws.amazon.com/bedrock/pricing/). Even after the worker schedules shutdown at 45 minutes, storage and the endpoint can keep accruing charges.

<details><summary>Editable flow · Mermaid</summary>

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

</details>

## Hands-on walkthrough

### 1. Test the contract and deploy the stack

```bash
git clone https://github.com/higorbarbosa/bedrock-private-inference-lab.git vb234
cd vb234
ls -1
```

Check that the listing includes `lab.py`. If it’s missing, check your directory with `pwd` before continuing.

```bash
python3 tests.py -v
python3 -u lab.py deploy
```

Expect four passing tests. In CloudFormation → Stacks, find the printed vaultbridge name. Under Events, wait for CREATE_COMPLETE. The instance profile may take several minutes. CAPABILITY_IAM acknowledges creation of a scoped role. If denied, review the failing logical resource instead of granting administrator access.

![All four contract tests passed in CloudShell.](images/aws6.png)

*All four contract tests passed in CloudShell.*


![Parameters resolves the SSM path to the Amazon Linux image for this run.](images/aws2.png)

*Parameters resolves the SSM path to the Amazon Linux image for this run.*


![Template shows the VPC range and both DNS settings.](images/aws4.png)

*Template shows the VPC range and both DNS settings.*


### 2. Collect your own evidence

```bash
python3 -u lab.py inspect
python3 dashboard.py
realpath vaultbridge.html
```

Inspect waits for the boot report and saves result.json. In CloudShell select **Actions → Download file**, paste the absolute HTML path and open the file locally. The remaining screens show our run. Your addresses, response and timings will vary. The page replays evidence, so switching tabs never invokes a model.

### 3. Inspect what leaves the branch

In **Intake**, select Next. Compare each identifier with the value in the outgoing JSON. Name, CPF and account have distinct placeholders. Both monetary values remain visible by design. Those amounts can still be identifying in combination with other data.


![The field contract excludes free text.](images/shot2.png)

*The field contract excludes free text.*


![Three aliases replace the identifiers before serialization.](images/shot3.png)

*Three aliases replace the identifiers before serialization.*


![The user message contains amounts and aliases only in the record.](images/shot4.png)

*The user message contains amounts and aliases only in the record.*


```bash
jq '{masked, raw, extra, region, prompt}' result.json
```

![Compare local rejections with the actual outgoing prompt.](images/aws8.png)

*Compare local rejections with the actual outgoing prompt.*

### 4. Prove the private path

Select **Network**. In the AWS console, open EC2 → Instances and find the instance ID from result.json. Under Networking check Public IPv4 address, then open the subnet's Route table. Check both. A private host could still have a NAT route.


![The branch has a private address and no public IPv4 address.](images/shot5.png)

*The branch has a private address and no public IPv4 address.*


![The only IPv4 destination is the local VPC range.](images/shot6.png)

*The only IPv4 destination is the local VPC range.*

Open VPC → Endpoints, select the matching vpce ID and check the service suffix **bedrock-runtime**. Follow the network interface to its private address. Without [private DNS](https://docs.aws.amazon.com/bedrock/latest/userguide/vpc-interface-endpoints.html), the default hostname could resolve outside this subnet and the worker would stop before inference.


![Look for available and private DNS enabled.](images/shot7.png)

*Look for available and private DNS enabled.*


![Both observations point to 10.76.1.21 in this run.](images/shot8.png)

*Both observations point to 10.76.1.21 in this run.*


```bash
jq '{instance, privateIp, publicIp, routes, endpoint, address, dns, service}' result.json
```

![The worker resolved the same IP that EC2 reported for the interface.](images/aws7.png)

*The worker resolved the same IP that EC2 reported for the interface.*

### 5. Identify the control that rejected each request

Select **Controls**. The first three checks run entirely in Python. The extra-field and raw cases share a rejection label because both violate the outgoing identity contract. No request reaches another AWS Region.


![An unprocessed record fails the identity check.](images/shot9.png)

*An unprocessed record fails the identity check.*


![Adding notes changes the contract and blocks submission.](images/shot10.png)

*Adding notes changes the contract and blocks submission.*


![The application rejected us-west-2 before making a call.](images/shot11.png)

*The application rejected us-west-2 before making a call.*

The next two probes use the network. A connection timeout calls for a routing or security group check. An authorization error means a service responded. Review both IAM and the endpoint policy before changing anything.


![TCP 444 timed out. This probe leaves the endpoint running.](images/shot12.png)

*TCP 444 timed out. This probe leaves the endpoint running.*


![The Nova Lite probe reached the service and returned AccessDeniedException.](images/shot13.png)

*The Nova Lite probe reached the service and returned AccessDeniedException.*


```bash
jq '{offline, denied, live, final}' result.json
```

![The same report distinguishes transport failure, access denial and success.](images/aws9.png)

*The same report distinguishes transport failure, access denial and success.*

### 6. Read the answer and measure the call

Under **Inference**, compare the generated sentence with the form. The output should preserve the person marker, BRL 12,500 in monthly income and BRL 35,000 requested. A fluent answer can still swap the two numbers.


![The response retains the person alias and both amounts.](images/shot14.png)

*The response retains the person alias and both amounts.*


![Converse reported 98 input and 39 output tokens.](images/shot15.png)

*Converse reported 98 input and 39 output tokens.*


![Preparation took 0.015 ms and restoration took 0.201 ms in this single run.](images/shot16.png)

*Preparation took 0.015 ms and restoration took 0.201 ms in this single run.*


```bash
jq '{tokenize_ms, elapsed_ms: .live.ms, service: .live.metrics, restore_ms, tokens: .live.usage}' result.json
```

![Read the service timing inside the total CLI interval.](images/aws10.png)

*Read the service timing inside the total CLI interval.*

The CLI took 782 ms, including 266 ms reported by Bedrock. The 516 ms difference also includes starting the CLI, obtaining credentials, signing and serialization. We did not measure pure network latency. One successful call cannot establish p95. Our first attempt returned a generic CLI failure. We isolated the port probe and improved diagnostics before replacing the worker. The original cause remains unknown.

### 7. Restore the name and audit the prompt

Select **Return**. The worker accepts exactly one person marker and rejects additional bracketed fields. In a real workflow, validate the response with a schema, bind random aliases to each request and restrict who can recover the mapping.


![Only Mariana's name returns to the sentence.](images/shot17.png)

*Only Mariana's name returns to the sentence.*


![Compare the raw model response with the analyst's note.](images/shot18.png)

*Compare the raw model response with the analyst's note.*


![The literal identifier search covers this outgoing prompt only.](images/shot19.png)

*The literal identifier search covers this outgoing prompt only.*

### 8. Remove the stack

```bash
python3 -u lab.py cleanup
```


![Run cleanup from the directory that contains the stack ID.](images/shot20.png)

*Run cleanup from the directory that contains the stack ID.*


![Resources during deletion. Runtime is the endpoint and BranchV2 is the simulated branch.](images/aws3.png)

*Resources during deletion. Runtime is the endpoint and BranchV2 is the simulated branch.*


![During cleanup, the role was already gone while the endpoint was still being removed.](images/aws1.png)

*During cleanup, the role was already gone while the endpoint was still being removed.*


![CloudFormation confirmed DELETE_COMPLETE for vaultbridge-1c56fee6.](images/aws11.png)

*CloudFormation confirmed DELETE_COMPLETE for vaultbridge-1c56fee6.*

Keep CloudShell open until DELETE_COMPLETE. If the waiter stops, inspect CloudFormation → Events. If you lose .vaultbridge, identify your exact stack in us-east-1 and select Delete. Confirm that its endpoint disappears from VPC and its instance terminates. Remove local reports when finished.

## Troubleshooting

- **No report.** Inspect reads the EC2 serial console. Wait for cloud-init, check the instance status and rerun inspect. It only reads results. If result.json contains a live error, review the Region, role, model ID and DNS before rebuilding. Never paste full diagnostic output into public issues.
- **Wrong answer.** Check the input, stop reason and alias count. A missing marker should send the case to a human. Never guess an identity.

## AIP-C01 exam tips

- **Data must stay on premises.** Run the gate and vault there, before any transmission. For private connectivity consider Direct Connect, routing and DNS forwarding to the endpoint. Keep TLS. Our branch was simulated on EC2 and used synthetic data in user data and reports.
- **Regional restrictions.** Check the actual inference destination, profiles and log locations. An Organizations SCP can constrain permissions across member accounts. A regional check in application code has much narrower scope.
- **Edge latency.** Compare on-site processing on Outposts with metropolitan Local Zones and carrier-edge Wavelength deployments. Benchmark the entire path. A regional model call still adds travel time.

## Summary

Mariana's name appeared in the analyst's note because the branch restored it after inference. PrivateLink handled connectivity, IAM constrained the model, and the application controlled the fields. The data remained pseudonymous and reversible. This exercise alone cannot establish regulatory compliance.
