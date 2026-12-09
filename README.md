# AWS Automation & Monitoring

## Project Overview
Built a suite of Python automation tools using boto3 that eliminate manual 
AWS operations — covering EC2 lifecycle management, automated S3 backups, 
full account inventory reporting, and real-time CPU monitoring with 
Lambda-based alerting.

This project demonstrates four core Cloud Engineer responsibilities: 
cost optimisation, data protection, governance, and incident response — 
all automated through code.

---

## Architecture Diagram
![Architecture Diagram](architecture-diagram.png)

---

## Tools Built

| Script | Purpose | AWS Services |
|--------|---------|--------------|
| `ec2_scheduler.py` | Start/stop EC2 instances by tag | EC2, boto3 |
| `s3_backup.py` | Back up local folders to S3 with timestamps | S3, boto3 |
| `aws_inventory.py` | Full account resource inventory report | EC2, S3, RDS, boto3 |
| `cpu_alarm_lambda.py` | Serverless CPU alert handler | Lambda, CloudWatch, SNS |

---

## Script 1 — EC2 Scheduler

### What it does
Lists EC2 instances by tag. `status` is read-only; `start` and `stop` preview target IDs by default and require `--apply` plus typed confirmation before changing instance state.

### Real world use case
Development servers only need to run during business hours. 
Scheduled via EventBridge, this script stops dev servers every evening 
and starts them every morning — saving ~65% on compute costs for 
non-production environments.

### Usage
\`\`\`bash
# Check status (read-only)
python ec2_scheduler.py status --tag-key Environment --tag-value dev

# Preview matching instances; no state change
python ec2_scheduler.py stop --tag-key Environment --tag-value dev

# Apply after reviewing the preview; type the exact action and IDs
python ec2_scheduler.py stop --tag-key Environment --tag-value dev --apply

# Start instances: preview first, then add --apply and confirm
python ec2_scheduler.py start --tag-key Environment --tag-value dev
python ec2_scheduler.py start --tag-key Environment --tag-value dev --apply

# Target a different environment
python ec2_scheduler.py stop --tag-key Environment --tag-value staging
\`\`\`

### Sample output
==================================================
EC2 Scheduler | 2026-04-05 20:14:35
Action: STATUS | Tag: Environment=dev
Found 1 instance(s):

testserver (i-08d4f98a0c653dc82) | t2.micro | running
---

## Script 2 — S3 Backup

### What it does
Previews files in a local folder before upload. Common secret-like filenames and directories are excluded; uploads require `--apply` and typed confirmation. Files are written under a timestamped S3 prefix. Filename filters cannot detect secrets inside ordinary files, so review the preview.

### Real world use case
Use this tool only for reviewed project files. Do not back up credentials, private keys, environment files, or sensitive personal data. Built-in filename filters are best-effort; inspect the preview for content that may contain secrets.

### Usage
\`\`\`bash
# Preview selected files first (no AWS calls)
python s3_backup.py "C:\path\to\folder" your-bucket-name

# Upload only after reviewing the preview; then type UPLOAD your-bucket-name
python s3_backup.py "C:\path\to\folder" your-bucket-name --apply
\`\`\`

### Verify backup from terminal
```bash
aws s3 ls s3://your-bucket-name --recursive --human-readable
```

### S3 structure created
your-bucket/
└── backups/
└── 2026-04-05_21-00-00/
├── file1.yaml
├── file2.py
└── subfolder/
└── file3.md
---

## Script 3 — AWS Resource Inventory

### What it does
Scans the entire AWS account and generates a formatted report of all 
EC2 instances, S3 buckets, and RDS databases — including state, type, 
IP addresses, and launch times. Saves output as JSON for programmatic use.

### Real world use case
The first thing a Cloud Engineer runs when joining a new company or 
auditing an existing AWS environment. Immediately surfaces forgotten 
running resources, cost anomalies, and compliance gaps. In this project 
it discovered a running EC2 and RDS instance from a previous deployment 
that had not been terminated — exactly the scenario this tool is built for.

### Usage
```bash
python aws_inventory.py
```

### Sample output
============================================================
AWS RESOURCE INVENTORY REPORT
Generated: 2026-04-05 21:23:21
EC2 INSTANCES (2 total)
Name:       testserver
ID:         i-08d4f98a0c653dc82
Type:       t2.micro
State:      terminated
...
S3 BUCKETS (3 total)
oke-aws-backup-280826303901 (created 2026-04-05)
...
RDS DATABASES (1 total)
pretashop-db | mysql 8.4.7 | db.t3.micro | available
SUMMARY: 2 EC2 | 3 S3 | 1 RDS
Report saved to inventory_report.json
---

## Lambda + CloudWatch — CPU Alert Handler

### What it does
A serverless Lambda function triggered by a CloudWatch alarm when any 
EC2 instance's CPU utilisation exceeds 80%. Logs the alarm details and 
delivers an email notification via SNS.

### Architecture
EC2 Instance (CPU > 80%)
↓
CloudWatch Alarm (CPUUtilization threshold)
↓
SNS Topic
├── Email notification → engineer inbox
└── Lambda trigger → cpu-alert-handler
↓
CloudWatch Logs (execution record)
### Deployment
1. Lambda → Create function → Python 3.12
2. Paste `cpu_alarm_lambda.py` code → Deploy
3. CloudWatch → Create alarm → EC2 CPUUtilization > 80%
4. Action: publish to SNS topic (email subscription)

### Testing
Tested via Lambda console test event using SNS-formatted JSON payload.
Execution logs confirm correct parsing of alarm name, state, and reason.

Production trigger: CloudWatch fires alarm when real EC2 CPU 
exceeds threshold — SNS delivers to both email and Lambda simultaneously.

---

## Prerequisites

### AWS CLI installed and configured
```bash
aws --version
aws configure
# Enter: Access Key ID, Secret Access Key, region (us-east-1), output (json)
```

### boto3 installed
```bash
pip install boto3
```

### Verify AWS connection
```bash
aws sts get-caller-identity
```

---

## Key Learnings

### boto3 — the AWS Python SDK
Every script uses boto3 to communicate with AWS APIs directly from Python. 
boto3 uses your configured credentials (`aws configure`) and translates 
Python function calls into signed AWS API requests.

### Tag-based resource management
The EC2 scheduler demonstrates why tagging matters in production. 
Without consistent tags, automation cannot target the right resources. 
A `Environment=dev` tag on every non-production resource enables 
automated cost controls across an entire organisation.

### Silent script failure
During development, scripts ran without output due to AWS SDK exceptions 
being swallowed. Added `2>&1` error capture and try/except blocks with 
`traceback.print_exc()` to surface hidden errors — a critical debugging 
practice for production automation scripts.

### Inventory-driven discovery
Running `aws_inventory.py` on a live account immediately surfaced 
resources from previous projects that had not been terminated — 
demonstrating the real operational value of automated inventory tooling 
beyond just a learning exercise.

---

## Cost
This project runs at **$0** on AWS Free Tier:
- boto3 API calls: no charge
- Lambda: 1M requests/month free
- CloudWatch: basic monitoring free
- SNS: 1M requests/month free
- S3: 5GB free
- **Always terminate EC2 and RDS instances after testing**

---

## Repository Structure
aws-automation-monitoring/
├── ec2_scheduler.py        # Start/stop EC2 by tag
├── s3_backup.py            # Back up local folder to S3
├── aws_inventory.py        # Full account inventory report
├── cpu_alarm_lambda.py     # CloudWatch CPU alarm handler
├── inventory_report.json   # Sample inventory output
├── architecture-diagram.png
└── README.md
---

## Related Projects
- [Project 1 — Manual Two-Tier Web Infrastructure](https://github.com/okeoghene-dev/aws-two-tier-web-infrastructure)
- [Project 2 — CloudFormation IaC](https://github.com/okeoghene-dev/aws-cloudformation-two-tier-infra)

---

## Author
**Okeoghene Esosuakpo**
Solutions Architect | okeoghene-dev.github.io
github.com/okeoghene-dev
