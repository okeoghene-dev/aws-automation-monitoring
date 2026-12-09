# AWS Automation & Monitoring

A small Python and Boto3 portfolio project for safe, tag-based EC2 operations, reviewed local-to-S3 backups, a regional AWS inventory example, and a Lambda handler for CloudWatch alarm events.

The inventory JSON and examples in this repository are synthetic. The scripts have not been validated against a live deployment as part of this repository review.

## Architecture

![Architecture Diagram](architecture-diagram.png)

## Tools

| File | Purpose | Scope |
|---|---|---|
| `ec2_scheduler.py` | Inspect and start/stop EC2 instances by tag | One selected region; mutations require preview and typed confirmation |
| `s3_backup.py` | Back up reviewed local files to an S3 bucket | Preview by default; excludes common secret-like paths by name |
| `aws_inventory.py` | Collect EC2, S3, and RDS inventory data | EC2/RDS in one region; S3 bucket listing |
| `cpu_alarm_lambda.py` | Parse and log an SNS alarm event | Event handler only; alarm and SNS resources are configured separately |

## Requirements and setup

Python 3.10 or newer and the pinned Boto3 dependency are required.

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Configure AWS credentials using your normal AWS profile or role. The inventory and EC2 preview commands make read-only AWS API calls. The S3 preview is local and makes no AWS calls. Only use `--apply` after reviewing the preview.

## EC2 start/stop

Check matching resources without changing them:

```bash
python ec2_scheduler.py status --tag-key Environment --tag-value dev
```

Start or stop commands show the exact target IDs by default and make no state changes. To proceed, add `--apply` and type the displayed action plus target IDs when prompted:

```bash
python ec2_scheduler.py stop --tag-key Environment --tag-value dev
python ec2_scheduler.py stop --tag-key Environment --tag-value dev --apply
```

The script is a manual CLI tool. This repository does not configure EventBridge or another schedule. Stopping instances outside working hours can reduce compute usage, but no savings amount has been calculated or measured here.

## S3 backup

Preview the selected files:

```bash
python s3_backup.py "path/to/folder" example-backup-bucket
```

After reviewing the list, add `--apply` and type `UPLOAD example-backup-bucket` to continue:

```bash
python s3_backup.py "path/to/folder" example-backup-bucket --apply
```

The script excludes common sensitive filenames and directories such as `.env*`, `.aws`, `.ssh`, private key files, and Terraform state files. This is filename-based filtering; it cannot detect secrets inside ordinary files. Review the preview and do not back up credentials, private keys, or sensitive personal data.

## Inventory

The default EC2/RDS query region is `us-east-1`. S3 is listed separately. The current collectors make one service request each: they do not enumerate all AWS regions or paginate every result. Describe the output as a regional snapshot, not a guaranteed full-account inventory.

By default, the script prints the report and does not write a JSON file. To save a live report, choose a separate local filename:

```bash
python aws_inventory.py --region us-east-1 --output inventory_report.local.json
```

The tracked `inventory_report.json` is synthetic, and the script refuses to overwrite it. `inventory_report.local.json` is ignored by Git.

## CPU alarm handler

The Lambda handler parses alarm fields from an SNS event and writes them to its logs. SNS is responsible for email delivery when an email subscription is configured; the Lambda code does not send email.

The project description uses a five-minute CloudWatch alarm evaluation period based on the manual alarm configuration. This repository contains no CloudWatch alarm or SNS provisioning template, so the wiring must be configured separately. A five-minute evaluation period is not instantaneous monitoring.

## Mocked tests

Run the local tests with:

```bash
python -m unittest discover -s tests -t . -v
```

The tests use mocks and temporary local files. They do not need AWS credentials and do not call AWS. They check the preview/confirmation gates, filename exclusions, inventory formatting, and SNS event parsing. These tests do not prove that AWS resources have been deployed or that an end-to-end alarm works.

## Costs

This repository does not include a verified cost estimate. Any real AWS use can incur charges depending on services, region, account eligibility, and usage. Review current AWS pricing before deploying resources.

## Repository layout

```text
aws-automation-monitoring/
├── aws_inventory.py
├── cpu_alarm_lambda.py
├── ec2_scheduler.py
├── inventory_report.json       # Synthetic sample
├── architecture-diagram.png
├── requirements.txt
├── s3_backup.py
└── tests/
    └── test_automation.py
```

## Related projects

- [Manual Two-Tier Web Infrastructure](https://github.com/okeoghene-dev/aws-two-tier-web-infrastructure)
- [CloudFormation Two-Tier Infrastructure](https://github.com/okeoghene-dev/aws-cloudformation-two-tier-infra)

## Author

**Okeoghene Esosuakpo** — [GitHub](https://github.com/okeoghene-dev)
