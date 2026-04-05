import boto3
import argparse
from datetime import datetime

def get_tagged_instances(ec2_client, tag_key, tag_value):
    """Find all EC2 instances with a specific tag"""
    response = ec2_client.describe_instances(
        Filters=[
            {'Name': f'tag:{tag_key}', 'Values': [tag_value]},
            {'Name': 'instance-state-name', 'Values': ['running', 'stopped']}
        ]
    )
    instances = []
    for reservation in response['Reservations']:
        for instance in reservation['Instances']:
            instances.append({
                'id': instance['InstanceId'],
                'state': instance['State']['Name'],
                'type': instance['InstanceType'],
                'name': next((tag['Value'] for tag in instance.get('Tags', []) 
                             if tag['Key'] == 'Name'), 'Unnamed')
            })
    return instances

def start_instances(ec2_client, instance_ids):
    """Start a list of EC2 instances"""
    if not instance_ids:
        print("No instances to start.")
        return
    response = ec2_client.start_instances(InstanceIds=instance_ids)
    for instance in response['StartingInstances']:
        print(f"Starting: {instance['InstanceId']} | "
              f"{instance['PreviousState']['Name']} → {instance['CurrentState']['Name']}")

def stop_instances(ec2_client, instance_ids):
    """Stop a list of EC2 instances"""
    if not instance_ids:
        print("No instances to stop.")
        return
    response = ec2_client.stop_instances(InstanceIds=instance_ids)
    for instance in response['StoppingInstances']:
        print(f"Stopping: {instance['InstanceId']} | "
              f"{instance['PreviousState']['Name']} → {instance['CurrentState']['Name']}")

def main():
    parser = argparse.ArgumentParser(description='EC2 Scheduler — Start/Stop by tag')
    parser.add_argument('action', choices=['start', 'stop', 'status'],
                       help='Action to perform')
    parser.add_argument('--tag-key', default='Environment',
                       help='Tag key to filter instances (default: Environment)')
    parser.add_argument('--tag-value', default='dev',
                       help='Tag value to filter instances (default: dev)')
    parser.add_argument('--region', default='us-east-1',
                       help='AWS region (default: us-east-1)')
    args = parser.parse_args()

    ec2_client = boto3.client('ec2', region_name=args.region)
    
    print(f"\n{'='*50}")
    print(f"EC2 Scheduler | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Action: {args.action.upper()} | Tag: {args.tag_key}={args.tag_value}")
    print(f"{'='*50}\n")

    instances = get_tagged_instances(ec2_client, args.tag_key, args.tag_value)
    
    if not instances:
        print(f"No instances found with tag {args.tag_key}={args.tag_value}")
        return

    # Debug line - remove after testing
    print(f"Raw instances found: {instances}")

    print(f"Found {len(instances)} instance(s):")
    for inst in instances:
        print(f"  - {inst['name']} ({inst['id']}) | {inst['type']} | {inst['state']}")
    print()

    if args.action == 'status':
        return

    instance_ids = [i['id'] for i in instances]
    
    if args.action == 'start':
        stopped = [i['id'] for i in instances if i['state'] == 'stopped']
        start_instances(ec2_client, stopped)
    elif args.action == 'stop':
        running = [i['id'] for i in instances if i['state'] == 'running']
        stop_instances(ec2_client, running)

    print(f"\nDone. Check AWS Console to confirm state change.")

if __name__ == '__main__':
    main()