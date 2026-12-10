import argparse
import boto3
import json
from datetime import datetime
from pathlib import Path

def get_ec2_inventory(region='us-east-1'):
    """Get all EC2 instances and their details"""
    ec2 = boto3.client('ec2', region_name=region)
    response = ec2.describe_instances()
    
    instances = []
    for reservation in response['Reservations']:
        for instance in reservation['Instances']:
            name = next((tag['Value'] for tag in instance.get('Tags', [])
                        if tag['Key'] == 'Name'), 'Unnamed')
            instances.append({
                'Name': name,
                'InstanceId': instance['InstanceId'],
                'InstanceType': instance['InstanceType'],
                'State': instance['State']['Name'],
                'PublicIP': instance.get('PublicIpAddress', 'None'),
                'PrivateIP': instance.get('PrivateIpAddress', 'None'),
                'LaunchTime': instance['LaunchTime'].strftime('%Y-%m-%d %H:%M')
            })
    return instances

def get_s3_inventory():
    """Get all S3 buckets"""
    s3 = boto3.client('s3')
    response = s3.list_buckets()
    
    buckets = []
    for bucket in response['Buckets']:
        buckets.append({
            'Name': bucket['Name'],
            'CreationDate': bucket['CreationDate'].strftime('%Y-%m-%d')
        })
    return buckets

def get_rds_inventory(region='us-east-1'):
    """Get all RDS instances"""
    rds = boto3.client('rds', region_name=region)
    response = rds.describe_db_instances()
    
    databases = []
    for db in response['DBInstances']:
        databases.append({
            'Identifier': db['DBInstanceIdentifier'],
            'Engine': f"{db['Engine']} {db['EngineVersion']}",
            'Class': db['DBInstanceClass'],
            'Status': db['DBInstanceStatus'],
            'MultiAZ': db['MultiAZ']
        })
    return databases

def print_report(ec2_instances, s3_buckets, rds_instances, region='us-east-1'):
    """Print a formatted inventory report"""
    print(f"\n{'='*60}")
    print(f"  AWS RESOURCE INVENTORY REPORT")
    print(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  EC2/RDS region: {region}")
    print(f"{'='*60}\n")

    print(f"EC2 INSTANCES ({len(ec2_instances)} total)")
    print(f"{'-'*60}")
    if ec2_instances:
        for i in ec2_instances:
            print(f"  Name:       {i['Name']}")
            print(f"  ID:         {i['InstanceId']}")
            print(f"  Type:       {i['InstanceType']}")
            print(f"  State:      {i['State']}")
            print(f"  Public IP:  {i['PublicIP']}")
            print(f"  Launched:   {i['LaunchTime']}")
            print()
    else:
        print("  No EC2 instances found.\n")

    print(f"S3 BUCKETS ({len(s3_buckets)} total)")
    print(f"{'-'*60}")
    if s3_buckets:
        for b in s3_buckets:
            print(f"  {b['Name']} (created {b['CreationDate']})")
    else:
        print("  No S3 buckets found.")
    print()

    print(f"RDS DATABASES ({len(rds_instances)} total)")
    print(f"{'-'*60}")
    if rds_instances:
        for db in rds_instances:
            print(f"  {db['Identifier']} | {db['Engine']} | "
                  f"{db['Class']} | {db['Status']}")
    else:
        print("  No RDS instances found.")
    print()

    print(f"{'='*60}")
    print(f"  SUMMARY: {len(ec2_instances)} EC2 | "
          f"{len(s3_buckets)} S3 | {len(rds_instances)} RDS")
    print(f"{'='*60}\n")

def main(argv=None):
    parser = argparse.ArgumentParser(description='AWS regional resource inventory')
    parser.add_argument('--region', default='us-east-1',
                        help='Region for EC2 and RDS queries (default: us-east-1)')
    parser.add_argument('--output',
                        help='Optional path for a live JSON report; omitted by default')
    args = parser.parse_args(argv)

    if args.output:
        output_path = Path(args.output)
        sample_path = Path(__file__).with_name('inventory_report.json')
        if output_path.resolve() == sample_path.resolve():
            parser.error('Refusing to overwrite the tracked synthetic sample; '
                         'choose a separate output path.')

    print('Querying EC2 and RDS in one region and listing S3 buckets...')
    ec2 = get_ec2_inventory(args.region)
    s3 = get_s3_inventory()
    rds = get_rds_inventory(args.region)
    print_report(ec2, s3, rds, args.region)

    if args.output:
        report = {
            'generated': datetime.now().isoformat(),
            'region': args.region,
            'ec2_instances': ec2,
            's3_buckets': s3,
            'rds_instances': rds
        }
        output_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f'Report saved to {output_path}')
    else:
        print('No JSON file written. Pass --output with a separate filename '
              'to save a live report.')


if __name__ == '__main__':
    main()
