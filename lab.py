import boto3, pathlib, json, secrets, base64, zlib, time, sys, ipaddress

p = pathlib.Path
region = "us-east-1"
ec = boto3.client("ec2", region_name=region)
cf = boto3.client("cloudformation", region_name=region)
state = p(".vaultbridge")


def ref(x):
    return {"Ref": x}


def att(x, k):
    return {"Fn::GetAtt": [x, k]}


def template():
    r = {}

    def add(name, kind, **props):
        r[name] = {"Type": "AWS::" + kind, "Properties": props}
        return ref(name)

    v = add(
        "Boundary",
        "EC2::VPC",
        CidrBlock="10.76.0.0/16",
        EnableDnsSupport=True,
        EnableDnsHostnames=True,
    )
    sub = add(
        "Private",
        "EC2::Subnet",
        VpcId=v,
        CidrBlock="10.76.1.0/24",
        MapPublicIpOnLaunch=False,
        AvailabilityZone={"Fn::Select": [0, {"Fn::GetAZs": ""}]},
    )

    def rule(**dest):
        return dict(IpProtocol="tcp", FromPort=443, ToPort=443, **dest)

    sg = add(
        "EndpointSG", "EC2::SecurityGroup", GroupDescription="Bedrock only", VpcId=v
    )
    client = add(
        "ClientSG",
        "EC2::SecurityGroup",
        GroupDescription="Private TLS",
        VpcId=v,
        SecurityGroupEgress=[rule(DestinationSecurityGroupId=sg)],
    )
    add(
        "AllowTLS",
        "EC2::SecurityGroupIngress",
        GroupId=sg,
        **rule(SourceSecurityGroupId=client)
    )
    policy = dict(
        Effect="Allow",
        Action="bedrock:InvokeModel",
        Resource="arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-micro-v1:0",
    )
    role = add(
        "Caller",
        "IAM::Role",
        AssumeRolePolicyDocument=dict(
            Version="2012-10-17",
            Statement=[
                dict(
                    Effect="Allow",
                    Action="sts:AssumeRole",
                    Principal=dict(Service="ec2.amazonaws.com"),
                )
            ],
        ),
        Policies=[
            dict(
                PolicyName="OnlyPrivateNova",
                PolicyDocument=dict(
                    Version="2012-10-17",
                    Statement=[
                        dict(
                            **policy,
                            Condition={
                                "StringEquals": {
                                    "aws:SourceVpce": ref("Runtime"),
                                    "aws:RequestedRegion": region,
                                }
                            }
                        )
                    ],
                ),
            )
        ],
    )
    add(
        "Runtime",
        "EC2::VPCEndpoint",
        VpcEndpointType="Interface",
        ServiceName="com.amazonaws.us-east-1.bedrock-runtime",
        PrivateDnsEnabled=True,
        VpcId=v,
        SubnetIds=[sub],
        SecurityGroupIds=[sg],
        PolicyDocument=dict(
            Version="2012-10-17", Statement=[dict(**policy, Principal="*")]
        ),
    )
    profile = add("Profile", "IAM::InstanceProfile", Roles=[role])
    script = """#!/bin/bash
shutdown -h +45
export AWS_PAGER=""
python3 - <<'WORKER'
""" + p("code/worker.py").read_text() + "\nWORKER\n"
    add(
        "BranchV2",
        "EC2::Instance",
        ImageId=ref("Linux"),
        InstanceType="t3.micro",
        SubnetId=sub,
        SecurityGroupIds=[client],
        IamInstanceProfile=profile,
        UserData=base64.b64encode(script.encode()).decode(),
    )
    return dict(
        Parameters={
            "Linux": dict(
                Type="AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>",
                Default="/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64",
            )
        },
        Resources=r,
    )


def status():
    s = cf.describe_stacks(StackName=state.read_text())["Stacks"][0]
    print(s["StackName"], s["StackStatus"])
    return s["StackStatus"]


def inspect():
    ids = {
        x["LogicalResourceId"]: x["PhysicalResourceId"]
        for x in cf.list_stack_resources(StackName=state.read_text())[
            "StackResourceSummaries"
        ]
    }
    ep = ec.describe_vpc_endpoints(VpcEndpointIds=[ids["Runtime"]])["VpcEndpoints"][0]
    eni = ec.describe_network_interfaces(NetworkInterfaceIds=ep["NetworkInterfaceIds"])[
        "NetworkInterfaces"
    ][0]
    rt = ec.describe_route_tables(
        Filters=[dict(Name="vpc-id", Values=[ids["Boundary"]])]
    )["RouteTables"]
    routes = [x.get("DestinationCidrBlock") for row in rt for x in row["Routes"]]
    vm = ec.describe_instances(InstanceIds=[ids["BranchV2"]])["Reservations"][0][
        "Instances"
    ][0]
    data = dict(
        instance=ids["BranchV2"],
        privateIp=vm["PrivateIpAddress"],
        publicIp=vm.get("PublicIpAddress", "None"),
        routes=routes,
        endpoint=ep["VpcEndpointId"],
        privateDns=ep["PrivateDnsEnabled"],
        address=eni["PrivateIpAddress"],
        state=ep["State"],
        service=ep["ServiceName"],
    )
    print(json.dumps(data, indent=2))
    for _ in range(40):
        log = (
            ec.get_console_output(InstanceId=ids["BranchV2"], Latest=True).get(
                "Output", ""
            )
            or ""
        )
        if "VBREPORT=" in log and ";ENDVB" in log:
            data.update(
                json.loads(
                    zlib.decompress(
                        base64.b64decode(log.split("VBREPORT=")[-1].split(";ENDVB")[0])
                    )
                )
            )
            print(json.dumps(data, indent=2))
            p("result.json").write_text(json.dumps(data, indent=2))
            return
        print(
            "Waiting for boot report",
            *[x for x in log.splitlines() if "Error:" in x][-1:]
        )
        time.sleep(10)
    raise RuntimeError("No report. Check cloud-init and clean up.")


cmd = sys.argv[1]
if cmd == "deploy":
    if state.exists():
        sys.exit("Existing stack file")
    name = "vaultbridge-" + secrets.token_hex(4)
    stack = cf.create_stack(
        StackName=name,
        TemplateBody=json.dumps(template()),
        Capabilities=["CAPABILITY_IAM"],
    )["StackId"]
    state.write_text(stack)
    print(name, flush=True)
    cf.get_waiter("stack_create_complete").wait(
        StackName=stack, WaiterConfig={"Delay": 10}
    )
    status()
elif cmd == "status":
    status()
elif cmd == "inspect":
    inspect()
elif cmd == "cleanup":
    stack = state.read_text()
    if (
        not stack.startswith("arn:aws:cloudformation:us-east-1:")
        or ":stack/vaultbridge-" not in stack
    ):
        sys.exit("Unexpected stack")
    cf.delete_stack(StackName=stack)
    cf.get_waiter("stack_delete_complete").wait(
        StackName=stack, WaiterConfig={"Delay": 10}
    )
    if status() == "DELETE_COMPLETE":
        state.unlink()
