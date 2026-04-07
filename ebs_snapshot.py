import boto3
import json
from datetime import datetime, timezone, timedelta

def get_volumes_to_backup(ec2_client, tag_key='Backup', tag_value='true'):
    """Find all EBS volumes tagged for backup"""
    response = ec2_client.describe_volumes(
        Filters=[
            {'Name': f'tag:{tag_key}', 'Values': [tag_value]}
        ]
    )
    volumes = []
    for volume in response['Volumes']:
        name = next((tag['Value'] for tag in volume.get('Tags', [])
                    if tag['Key'] == 'Name'), 'Unnamed')
        instance_id = None
        if volume.get('Attachments'):
            instance_id = volume['Attachments'][0]['InstanceId']
        volumes.append({
            'VolumeId': volume['VolumeId'],
            'Name': name,
            'Size': volume['Size'],
            'State': volume['State'],
            'InstanceId': instance_id
        })
    return volumes

def create_snapshot(ec2_client, volume_id, volume_name):
    """Create a snapshot of an EBS volume"""
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d-%H-%M')
    description = f"DR-Backup-{volume_name}-{timestamp}"
    
    response = ec2_client.create_snapshot(
        VolumeId=volume_id,
        Description=description,
        TagSpecifications=[
            {
                'ResourceType': 'snapshot',
                'Tags': [
                    {'Key': 'Name', 'Value': description},
                    {'Key': 'CreatedBy', 'Value': 'dr-automation'},
                    {'Key': 'SourceVolume', 'Value': volume_id},
                    {'Key': 'BackupDate', 'Value': timestamp}
                ]
            }
        ]
    )
    return response['SnapshotId']

def delete_old_snapshots(ec2_client, retention_days=7):
    """Delete snapshots older than retention_days"""
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=retention_days)
    
    response = ec2_client.describe_snapshots(
        Filters=[
            {'Name': 'tag:CreatedBy', 'Values': ['dr-automation']}
        ],
        OwnerIds=['self']
    )
    
    deleted = []
    for snapshot in response['Snapshots']:
        if snapshot['StartTime'] < cutoff_date:
            ec2_client.delete_snapshot(SnapshotId=snapshot['SnapshotId'])
            deleted.append(snapshot['SnapshotId'])
            print(f"  Deleted old snapshot: {snapshot['SnapshotId']} "
                  f"(created {snapshot['StartTime'].strftime('%Y-%m-%d')})")
    return deleted

def create_ami_backup(ec2_client, instance_id, instance_name):
    """Create a full AMI backup of an EC2 instance"""
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d-%H-%M')
    ami_name = f"DR-AMI-{instance_name}-{timestamp}"
    
    response = ec2_client.create_image(
        InstanceId=instance_id,
        Name=ami_name,
        Description=f"Full DR backup of {instance_name} at {timestamp}",
        NoReboot=True,
        TagSpecifications=[
            {
                'ResourceType': 'image',
                'Tags': [
                    {'Key': 'Name', 'Value': ami_name},
                    {'Key': 'CreatedBy', 'Value': 'dr-automation'},
                    {'Key': 'SourceInstance', 'Value': instance_id}
                ]
            }
        ]
    )
    return response['ImageId']

def main():
    region = 'us-east-1'
    ec2_client = boto3.client('ec2', region_name=region)
    
    print(f"\n{'='*60}")
    print(f"  EBS SNAPSHOT AUTOMATION — DR BACKUP")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Region: {region}")
    print(f"{'='*60}\n")

    # Step 1 — Find volumes to back up
    print("Step 1: Finding volumes tagged Backup=true...")
    volumes = get_volumes_to_backup(ec2_client)
    
    if not volumes:
        print("  No volumes found with tag Backup=true")
        print("  Tag your EC2 instance volumes with Backup=true to enable DR snapshots\n")
    else:
        print(f"  Found {len(volumes)} volume(s) to back up:\n")
        for v in volumes:
            print(f"  Volume: {v['Name']} ({v['VolumeId']})")
            print(f"  Size: {v['Size']}GB | State: {v['State']}")
            if v['InstanceId']:
                print(f"  Attached to: {v['InstanceId']}")
            print()

    # Step 2 — Create snapshots
    print("Step 2: Creating snapshots...")
    created_snapshots = []
    if volumes:
        for volume in volumes:
            snapshot_id = create_snapshot(
                ec2_client, volume['VolumeId'], volume['Name']
            )
            created_snapshots.append(snapshot_id)
            print(f"  ✓ Snapshot created: {snapshot_id} "
                  f"for volume {volume['VolumeId']}")
    else:
        print("  No volumes to snapshot — skipping")
    
    # Step 2b — Create AMI for full instance backup (query instances directly by tag)
    print("Step 2b: Creating AMI for full instance recovery...")
    created_amis = []
    inst_response = ec2_client.describe_instances(
        Filters=[{'Name': 'tag:Backup', 'Values': ['true']}]
    )
    instances_to_backup = {}
    for reservation in inst_response['Reservations']:
        for inst in reservation['Instances']:
            iid = inst['InstanceId']
            iname = next((t['Value'] for t in inst.get('Tags', []) if t['Key'] == 'Name'), iid)
            instances_to_backup[iid] = iname

    if not instances_to_backup:
        print("  No instances found with tag Backup=true — skipping")
    else:
        for iid, iname in instances_to_backup.items():
            ami_id = create_ami_backup(ec2_client, iid, iname)
            created_amis.append(ami_id)
            print(f"  ✓ AMI created: {ami_id} for instance {iid} ({iname})")

    # Step 3 — Clean up old snapshots
    print(f"\nStep 3: Removing snapshots older than 7 days...")
    deleted = delete_old_snapshots(ec2_client, retention_days=7)
    if not deleted:
        print("  No old snapshots to remove")

    # Step 4 — Summary
    print(f"\n{'='*60}")
    print(f"  BACKUP SUMMARY")
    print(f"  AMIs created: {len(created_amis)}")
    print(f"  Snapshots created: {len(created_snapshots)}")
    print(f"  Snapshots deleted: {len(deleted)}")
    print(f"  Retention policy: 7 days")
    print(f"  RTO target: 1 hour")
    print(f"  RPO target: 1 hour (run this script hourly via EventBridge)")
    print(f"{'='*60}\n")

    # Save run log
    log = {
        'timestamp': datetime.now().isoformat(),
        'region': region,
        'volumes_found': len(volumes),
        'snapshots_created': created_snapshots,
        'amis_created': created_amis,
        'snapshots_deleted': deleted,
        'rto_target': '1 hour',
        'rpo_target': '1 hour'
    }
    with open('snapshot_log.json', 'w') as f:
        json.dump(log, f, indent=2)
    print("Run log saved to snapshot_log.json")

if __name__ == '__main__':
    main()