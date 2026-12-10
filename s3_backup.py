import boto3
import fnmatch
from datetime import datetime
from pathlib import Path


EXCLUDED_DIRECTORIES = {".aws", ".git", ".ssh", ".venv", "venv"}
SENSITIVE_FILE_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.tfstate",
    "*.tfstate.*",
    "*secret*",
    "*credential*",
    "id_rsa*",
    "id_ed25519*",
    ".netrc",
    ".npmrc",
)


def is_excluded_file(file_path, root):
    """Exclude common secret files and sensitive directories by name."""
    relative_path = file_path.relative_to(root)
    if any(part.lower() in EXCLUDED_DIRECTORIES
           for part in relative_path.parts[:-1]):
        return True
    filename = relative_path.name.lower()
    return any(fnmatch.fnmatchcase(filename, pattern)
               for pattern in SENSITIVE_FILE_PATTERNS)


def create_bucket_if_not_exists(s3_client, bucket_name, region):
    """Create S3 bucket if it doesn't already exist."""
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        print(f"Bucket '{bucket_name}' already exists.")
    except s3_client.exceptions.ClientError:
        if region == "us-east-1":
            s3_client.create_bucket(Bucket=bucket_name)
        else:
            s3_client.create_bucket(
                Bucket=bucket_name,
                CreateBucketConfiguration={"LocationConstraint": region},
            )
        print(f"Created bucket '{bucket_name}'.")


def backup_folder_to_s3(
    local_folder,
    bucket_name,
    region="us-east-1",
    apply=False,
    input_fn=None,
):
    """Preview a folder backup; upload only after explicit confirmation."""
    folder_path = Path(local_folder)
    if not folder_path.is_dir():
        raise FileNotFoundError(f"Folder '{local_folder}' does not exist.")

    all_files = sorted(
        (path for path in folder_path.rglob("*") if path.is_file()),
        key=lambda path: str(path.relative_to(folder_path)).lower(),
    )
    excluded = [path for path in all_files
                if is_excluded_file(path, folder_path)]
    files = [path for path in all_files
             if not is_excluded_file(path, folder_path)]

    print(f"Backup preview for s3://{bucket_name}:")
    print(f"  Files selected: {len(files)}")
    for file_path in files:
        print(f"  + {file_path.relative_to(folder_path)}")
    if excluded:
        print(f"  Files excluded by name/path: {len(excluded)}")
        for file_path in excluded:
            print(f"  - {file_path.relative_to(folder_path)}")
    print(
        "Filtering checks known filenames and directories only; "
        "inspect the selected files for secrets."
    )

    if not files:
        print("No eligible files found; nothing to upload.")
        return 0
    if not apply:
        print("Preview only. No bucket or upload API calls were made.")
        print("Rerun with --apply to review and confirm the upload.")
        return 0

    if input_fn is None:
        input_fn = input
    expected = f"UPLOAD {bucket_name}"
    answer = input_fn(f"Type '{expected}' to upload these files: ").strip()
    if answer != expected:
        print("Confirmation did not match; upload cancelled.")
        return 0

    s3_client = boto3.client("s3", region_name=region)
    create_bucket_if_not_exists(s3_client, bucket_name, region)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_prefix = f"backups/{timestamp}/"
    success_count = 0

    for file_path in files:
        relative_path = file_path.relative_to(folder_path)
        s3_key = f"{backup_prefix}{relative_path.as_posix()}"
        try:
            s3_client.upload_file(str(file_path), bucket_name, s3_key)
            print(f"  Uploaded: {relative_path}")
            success_count += 1
        except Exception as error:
            print(f"  Failed: {relative_path} — Error: {error}")

    print(f"Backup complete: {success_count}/{len(files)} files uploaded.")
    print(f"Location: s3://{bucket_name}/{backup_prefix}")
    print(f"Timestamp: {timestamp}")
    return success_count


if __name__ == "__main__":
    import argparse
    import traceback

    parser = argparse.ArgumentParser(description="S3 Backup")
    parser.add_argument("folder", help="Local folder path to back up")
    parser.add_argument("bucket", help="Destination bucket name")
    parser.add_argument("--region", default="us-east-1", help="AWS region")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="After preview, ask for typed confirmation and upload files",
    )
    args = parser.parse_args()

    try:
        backup_folder_to_s3(
            args.folder,
            args.bucket,
            args.region,
            apply=args.apply,
        )
    except Exception as error:
        print(f"ERROR: {error}")
        traceback.print_exc()
