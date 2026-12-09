import boto3
import argparse
from datetime import datetime


def get_tagged_instances(ec2_client, tag_key, tag_value):
    """Find all EC2 instances with a specific tag."""
    response = ec2_client.describe_instances(
        Filters=[
            {"Name": f"tag:{tag_key}", "Values": [tag_value]},
            {"Name": "instance-state-name", "Values": ["running", "stopped"]},
        ]
    )
    instances = []
    for reservation in response["Reservations"]:
        for instance in reservation["Instances"]:
            instances.append({
                "id": instance["InstanceId"],
                "state": instance["State"]["Name"],
                "type": instance["InstanceType"],
                "name": next(
                    (tag["Value"] for tag in instance.get("Tags", [])
                     if tag["Key"] == "Name"),
                    "Unnamed",
                ),
            })
    return instances


def start_instances(ec2_client, instance_ids, confirmed=False):
    """Start instances only after the caller confirms the preview."""
    if not instance_ids:
        print("No stopped instances to start.")
        return
    print(f"Start target IDs: {', '.join(instance_ids)}")
    if not confirmed:
        print("Preview only. No EC2 start API call was made.")
        return
    response = ec2_client.start_instances(InstanceIds=instance_ids)
    for instance in response["StartingInstances"]:
        print(
            f"Starting: {instance['InstanceId']} | "
            f"{instance['PreviousState']['Name']} → "
            f"{instance['CurrentState']['Name']}"
        )


def stop_instances(ec2_client, instance_ids, confirmed=False):
    """Stop instances only after the caller confirms the preview."""
    if not instance_ids:
        print("No running instances to stop.")
        return
    print(f"Stop target IDs: {', '.join(instance_ids)}")
    if not confirmed:
        print("Preview only. No EC2 stop API call was made.")
        return
    response = ec2_client.stop_instances(InstanceIds=instance_ids)
    for instance in response["StoppingInstances"]:
        print(
            f"Stopping: {instance['InstanceId']} | "
            f"{instance['PreviousState']['Name']} → "
            f"{instance['CurrentState']['Name']}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="EC2 start/stop utility — preview before changing instances"
    )
    parser.add_argument(
        "action",
        choices=["start", "stop", "status"],
        help="Action to perform",
    )
    parser.add_argument(
        "--tag-key",
        default="Environment",
        help="Tag key to filter instances (default: Environment)",
    )
    parser.add_argument(
        "--tag-value",
        default="dev",
        help="Tag value to filter instances (default: dev)",
    )
    parser.add_argument(
        "--region",
        default="us-east-1",
        help="AWS region (default: us-east-1)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="After preview, require typed confirmation before changing instances",
    )
    args = parser.parse_args()

    ec2_client = boto3.client("ec2", region_name=args.region)
    print(
        f"\nEC2 start/stop utility | "
        f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    print(f"Action: {args.action.upper()} | Tag: {args.tag_key}={args.tag_value}")

    instances = get_tagged_instances(ec2_client, args.tag_key, args.tag_value)
    if not instances:
        print(f"No instances found with tag {args.tag_key}={args.tag_value}")
        return

    print(f"Matching instances ({len(instances)}):")
    for instance in instances:
        print(
            f"  {instance['name']} ({instance['id']}) | "
            f"{instance['type']} | {instance['state']}"
        )

    if args.action == "status":
        return

    if args.action == "start":
        targets = [i["id"] for i in instances if i["state"] == "stopped"]
    else:
        targets = [i["id"] for i in instances if i["state"] == "running"]

    if not targets:
        print(f"No instances need the requested {args.action} action.")
        return

    print(f"Planned {args.action} targets: {', '.join(targets)}")
    if not args.apply:
        print("Preview only. No EC2 state-change API call was made.")
        print("Rerun with --apply to review and confirm this exact target list.")
        return

    expected = f"{args.action.upper()} {','.join(targets)}"
    try:
        answer = input(f"Type '{expected}' to continue: ").strip()
    except EOFError:
        print("No confirmation received; action cancelled.")
        return
    if answer != expected:
        print("Confirmation did not match; action cancelled.")
        return

    if args.action == "start":
        start_instances(ec2_client, targets, confirmed=True)
    else:
        stop_instances(ec2_client, targets, confirmed=True)


if __name__ == "__main__":
    main()
