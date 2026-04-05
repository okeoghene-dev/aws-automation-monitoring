import boto3
import os
import sys
from datetime import datetime
from pathlib import Path

def create_bucket_if_not_exists(s3_client, bucket_name, region):
    """Create S3 bucket if it doesn't already exist"""
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        print(f"Bucket '{bucket_name}' already exists.")
    except s3_client.exceptions.ClientError:
        if region == 'us-east-1':
            s3_client.create_bucket(Bucket=bucket_name)
        else:
            s3_client.create_bucket(
                Bucket=bucket_name,
                CreateBucketConfiguration={'LocationConstraint': region}
            )
        print(f"Created bucket '{bucket_name}'.")

def backup_folder_to_s3(local_folder, bucket_name, region='us-east-1'):
    """Back up all files in a local folder to S3 with timestamp prefix"""
    s3_client = boto3.client('s3', region_name=region)
    folder_path = Path(local_folder)

    if not folder_path.exists():
        print(f"Error: Folder '{local_folder}' does not exist.")
        sys.exit(1)

    create_bucket_if_not_exists(s3_client, bucket_name, region)

    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    backup_prefix = f"backups/{timestamp}/"

    files = list(folder_path.rglob('*'))
    files = [f for f in files if f.is_file()]

    if not files:
        print("No files found to back up.")
        return

    print(f"\nBacking up {len(files)} file(s) to s3://{bucket_name}/{backup_prefix}")
    print(f"{'='*50}")

    success_count = 0
    for file_path in files:
        relative_path = file_path.relative_to(folder_path)
        s3_key = f"{backup_prefix}{relative_path}"
        try:
            s3_client.upload_file(str(file_path), bucket_name, s3_key)
            print(f"  ✓ {relative_path}")
            success_count += 1
        except Exception as e:
            print(f"  ✗ {relative_path} — Error: {e}")

    print(f"\nBackup complete: {success_count}/{len(files)} files uploaded.")
    print(f"Location: s3://{bucket_name}/{backup_prefix}")
    print(f"Timestamp: {timestamp}")

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='S3 Backup')
    parser.add_argument('folder', help='Local folder path to back up')
    parser.add_argument('bucket', help='S3 bucket name')
    parser.add_argument('--region', default='us-east-1', help='AWS region')
    args = parser.parse_args()

    print(f"\n{'='*50}")
    print(f"S3 Backup Tool")
    print(f"Source folder: {args.folder}")
    print(f"Destination bucket: {args.bucket}")
    print(f"Region: {args.region}")
    print(f"{'='*50}\n")

    try:
        backup_folder_to_s3(args.folder, args.bucket, args.region)
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()