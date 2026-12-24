FICTIONAL COMPANY. Created for a learning project.

# SuperFiction Ltd. — Backup and Disaster Recovery Policy

| Field | Value |
|---|---|
| Document ID | SF-POL-004 |
| Version | 2.0 |
| Owner | VP Engineering |
| Approved by | Security Committee |
| Effective date | 2026-03-16 |
| Next review | 2027-03-16 |

## 1. Purpose and scope

### 1.1 Purpose
This policy defines how SuperFiction backs up its data and recovers its service after a major outage or disaster.

### 1.2 Scope
This policy applies to the Tier-1 systems listed in section 2.3 of the Information Security Policy (SF-POL-001). Other systems are backed up at the discretion of their owners.

## 2. Backups

### 2.1 Backup frequency
- The Aurora PostgreSQL databases, including the transcript metadata, are backed up continuously with point-in-time recovery, plus an automated snapshot every 6 hours.
- S3 buckets holding transcripts use versioning, and are backed up daily using AWS Backup.
- Chatbot configuration and infrastructure definitions are stored as code in GitHub and are backed up daily.

### 2.2 Backup security
Backups are encrypted using AES-256 with AWS KMS keys, as described in section 2.3 of the Encryption and Data Protection Policy (SF-POL-003). Backup vaults use AWS Backup Vault Lock, so backups cannot be deleted or changed before they expire, including by administrators.

### 2.3 Backup monitoring
Backup jobs are monitored automatically. A failed backup job raises an alert to the on-call SRE, who must investigate it within 1 business day.

## 3. Backup location
Backups are stored in the primary region, eu-west-1 (Ireland), and copied automatically to a second region, eu-central-1 (Frankfurt). These backup copies are held in a separate AWS account (`sf-backup`), to which production engineers have no access.

## 4. Retention

### 4.1 Backup retention period
All backups of Tier-1 systems are retained for 35 days, and are then deleted automatically.

### 4.2 Interaction with transcript retention
Transcripts deleted from production, either at the end of their retention period or at a customer's request, remain in backups until those backups expire within the period set in section 4.1. Backups are not used to restore data a customer has deleted, except to recover from a disaster.

## 5. Restore testing
The SRE team performs a restore test of the production database and a sample of transcript data quarterly. Results, including the time taken to restore, are recorded and reviewed by the VP Engineering.

## 6. Disaster recovery

### 6.1 Recovery objectives
For the production chatbot platform:
- **Recovery Point Objective (RPO):** 6 hours
- **Recovery Time Objective (RTO):** 12 hours

### 6.2 Disaster recovery plan
The disaster recovery plan describes how the service is restored in eu-central-1 if eu-west-1 becomes unavailable. The plan is maintained by the SRE team and reviewed annually.

### 6.3 Disaster recovery testing
A full failover test to eu-central-1 is performed twice a year. Findings are tracked to completion, and a summary is available to customers under NDA.

### 6.4 Model provider outages
If an approved LLM provider is unavailable, the LLM gateway automatically fails over to a secondary approved provider, as described in section 5.2 of the AI and Third-Party Model Providers Policy (SF-POL-006).

## Revision history

| Version | Date | Change |
|---|---|---|
| 2.0 | 2026-03-16 | Updated retention and backup frequency. |
| 1.4 | 2025-03-03 | Annual review. |
