# Disaster Recovery Runbook
## AWS Two-Tier Web Infrastructure

**Author:** Okeoghene Esosuakpo
**Last Updated:** April 2026
**Version:** 1.0

---

## DR Targets

| Metric | Target | Method |
|--------|--------|--------|
| RTO (Recovery Time Objective) | 60 minutes | CloudFormation redeploy + AMI restore |
| RPO (Recovery Point Objective) | 60 minutes | Hourly EBS snapshots + S3 replication |

---

## Backup Schedule

| Resource | Backup Type | Frequency | Retention |
|----------|-------------|-----------|-----------|
| EC2 EBS Volume | EBS Snapshot | Hourly | 7 days |
| EC2 Instance | AMI | Weekly | 4 weeks |
| S3 Static Assets | Cross-Region Replication | Real-time | Indefinite |
| Infrastructure | CloudFormation Template | On change | Git history |

---

## Disaster Scenarios & Response

### Scenario 1 — EC2 Instance Failure
**Symptoms:** Web server unreachable, EC2 in stopped/terminated state
**Impact:** Website down, users cannot access application
**RTO:** 15 minutes

**Recovery Steps:**
1. Log into AWS Console → EC2
2. Launch new instance from latest DR AMI:
```bash
aws ec2 describe-images \
  --owners self \
  --filters "Name=tag:CreatedBy,Values=dr-automation" \
  --query "sort_by(Images,&CreationDate)[-1].ImageId" \
  --output text \
  --region us-east-1
```
3. Launch t2.micro from that AMI ID in the public subnet
4. Attach existing security group `sg-web`
5. Verify web server is running:
```bash
curl http://[new-public-ip]
```
6. Update DNS or load balancer to point to new IP
7. **Estimated time: 10-15 minutes**

---

### Scenario 2 — Data Corruption (EBS Volume)
**Symptoms:** Application returning errors, database queries failing,
corrupted files on disk
**Impact:** Data integrity compromised, application unstable
**RTO:** 30 minutes | **RPO:** Up to 1 hour of data loss

**Recovery Steps:**
1. Stop the affected EC2 instance
2. Find the latest clean snapshot:
```bash
aws ec2 describe-snapshots \
  --owner-ids self \
  --filters "Name=tag:CreatedBy,Values=dr-automation" \
  --query "sort_by(Snapshots,&StartTime)[-1].{ID:SnapshotId,Date:StartTime}" \
  --output table \
  --region us-east-1
```
3. Create a new volume from the snapshot:
```bash
aws ec2 create-volume \
  --snapshot-id snap-xxxxxxxxx \
  --availability-zone us-east-1a \
  --volume-type gp2 \
  --region us-east-1
```
4. Detach the corrupted volume from EC2
5. Attach the new volume to EC2
6. Start EC2 and verify application
7. **Estimated time: 20-30 minutes**

---

### Scenario 3 — Full Region Failure (us-east-1 down)
**Symptoms:** All AWS services in us-east-1 unavailable
**Impact:** Complete infrastructure loss
**RTO:** 60 minutes | **RPO:** Up to 1 hour of data loss

**Recovery Steps:**
1. Switch AWS CLI to DR region:
```bash
export AWS_DEFAULT_REGION=us-west-2
```
2. Verify S3 data exists in DR region:
```bash
aws s3 ls s3://[dr-bucket-us-west-2] --region us-west-2
```
3. Deploy infrastructure in us-west-2 using CloudFormation:
```bash
aws cloudformation create-stack \
  --stack-name dr-recovery-stack \
  --template-body file://infrastructure.yaml \
  --parameters \
    ParameterKey=KeyPairName,ParameterValue=your-key-name \
    ParameterKey=YourIPAddress,ParameterValue=x.x.x.x/32 \
  --region us-west-2
```
4. Wait for CREATE_COMPLETE (~5 minutes):
```bash
aws cloudformation wait stack-create-complete \
  --stack-name dr-recovery-stack \
  --region us-west-2
```
5. Get new web server URL from outputs:
```bash
aws cloudformation describe-stacks \
  --stack-name dr-recovery-stack \
  --region us-west-2 \
  --query "Stacks[0].Outputs"
```
6. Restore latest EBS snapshot to new volume in us-west-2
7. Update DNS to point to us-west-2 endpoint
8. **Estimated time: 45-60 minutes**

---

### Scenario 4 — Accidental S3 Data Deletion
**Symptoms:** Static assets missing, application errors loading resources
**Impact:** Degraded user experience, missing images/CSS/JS
**RTO:** 5 minutes

**Recovery Steps:**
1. Check replication bucket in us-west-2:
```bash
aws s3 ls s3://[dr-bucket-us-west-2] --recursive --region us-west-2
```
2. Copy missing files back to primary bucket:
```bash
aws s3 sync s3://[dr-bucket-us-west-2] \
  s3://[primary-bucket-us-east-1] \
  --region us-east-1
```
3. Verify files restored:
```bash
aws s3 ls s3://[primary-bucket-us-east-1] --recursive
```
4. **Estimated time: 2-5 minutes**

---

## Automation Commands

### Run manual backup now
```bash
python ebs_snapshot.py
```

### Check all existing snapshots
```bash
aws ec2 describe-snapshots \
  --owner-ids self \
  --filters "Name=tag:CreatedBy,Values=dr-automation" \
  --query "Snapshots[*].{ID:SnapshotId,Volume:VolumeId,Date:StartTime,Desc:Description}" \
  --output table \
  --region us-east-1
```

### Check all DR AMIs
```bash
aws ec2 describe-images \
  --owners self \
  --filters "Name=tag:CreatedBy,Values=dr-automation" \
  --query "Images[*].{ID:ImageId,Name:Name,State:State,Date:CreationDate}" \
  --output table \
  --region us-east-1
```

### Check S3 replication status
```bash
aws s3api get-bucket-replication \
  --bucket [primary-bucket-name] \
  --region us-east-1
```

### Verify DR region bucket has data
```bash
aws s3 ls s3://[dr-bucket-us-west-2] \
  --recursive --human-readable \
  --region us-west-2
```

---

## DR Contact & Escalation

| Role | Responsibility |
|------|---------------|
| Cloud Engineer | Execute recovery steps 1-6 |
| Solutions Architect | Approve region failover decision |
| Business Owner | Communicate downtime to stakeholders |

---

## Post-Recovery Checklist

After any recovery event, complete the following:

- [ ] Verify application is fully functional
- [ ] Confirm all data is intact and consistent
- [ ] Document what failed, when, and why
- [ ] Update this runbook with lessons learned
- [ ] Re-enable automated backups in recovered environment
- [ ] Notify stakeholders that service is restored
- [ ] Schedule post-mortem meeting within 24 hours
- [ ] Review whether RTO/RPO targets were met

---

## Runbook Test Schedule

This runbook should be tested quarterly:
- Simulate Scenario 1 (EC2 failure) every 3 months
- Simulate Scenario 4 (S3 deletion) every 3 months
- Full region failover drill (Scenario 3) annually