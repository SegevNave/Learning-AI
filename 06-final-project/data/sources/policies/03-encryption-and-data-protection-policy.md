FICTIONAL COMPANY. Created for a learning project.

# SuperFiction Ltd. — Encryption and Data Protection Policy

| Field | Value |
|---|---|
| Document ID | SF-POL-003 |
| Version | 2.0 |
| Owner | Head of Security (encryption); DPO (data protection) |
| Approved by | Security Committee |
| Effective date | 2026-01-26 |
| Next review | 2027-01-26 |

## 1. Purpose and scope

### 1.1 Purpose
This policy defines how SuperFiction encrypts data and how it collects, retains and deletes customer data, in particular chatbot conversation transcripts.

### 1.2 Scope
This policy applies to all data classified as Confidential or Restricted, as defined in section 3.2 of the Information Security Policy (SF-POL-001).

## 2. Encryption

### 2.1 Encryption at rest
All Confidential and Restricted data is encrypted at rest using AES-256. This includes the Aurora PostgreSQL databases, S3 buckets, EBS volumes and backups. Encryption is enforced by AWS configuration rules, and unencrypted storage is flagged automatically.

### 2.2 Encryption in transit
All data in transit over public networks is encrypted using TLS 1.2 or higher. TLS 1.0 and 1.1 are disabled on all public endpoints. Traffic between internal services within the production environment is also encrypted with TLS.

### 2.3 Key management
Encryption keys are managed in AWS Key Management Service (KMS). Customer-managed KMS keys are rotated automatically every 12 months. Access to key administration is limited to the SRE role and the security team, and all key usage is logged in AWS CloudTrail.

### 2.4 Laptops
All company laptops are managed through Kandji and use full-disk encryption (FileVault). Laptops that are not encrypted cannot access company systems.

## 3. Data location

### 3.1 Data residency
Customer data, including conversation transcripts, is stored in the AWS eu-west-1 (Ireland) region. Backups are replicated to eu-central-1 (Frankfurt), as described in section 3 of the Backup and Disaster Recovery Policy (SF-POL-004). Customer data is not stored outside the European Union.

### 3.2 Model provider processing
Conversation content sent to LLM providers is processed only in EU regions of the approved providers, as described in the AI and Third-Party Model Providers Policy (SF-POL-006).

## 4. Conversation transcripts

### 4.1 Retention
By default, conversation transcripts are retained for 90 days from the date of the conversation and then deleted automatically. Customers can configure a retention period between 30 and 365 days in the admin console. Customers can also delete individual transcripts at any time.

### 4.2 PII redaction
Before transcripts are written to the transcript store, an automated redaction service detects and masks payment card numbers, national ID numbers, email addresses and phone numbers. Customers can turn on additional redaction categories in the admin console.

### 4.3 Use of transcripts
SuperFiction uses transcripts only to provide the service to the customer that owns them. Transcripts are never used to train or fine-tune any model, by SuperFiction or by a third party, without the customer's written opt-in.

### 4.4 Data subject requests
Requests from end users to access or delete their data are passed to the relevant customer, as the data controller. SuperFiction fulfils customer instructions about such requests within 10 business days.

## 5. Deletion at contract end

### 5.1 Deletion timeline
When a customer contract ends, all of the customer's data, including transcripts and chatbot configuration, is deleted from production systems within 30 days. Data in backups expires within the backup retention period set in section 4.1 of the Backup and Disaster Recovery Policy (SF-POL-004).

### 5.2 Deletion confirmation
On request, SuperFiction provides the customer with a written confirmation of deletion, signed by the DPO.

### 5.3 Data export
Before the contract ends, customers can export their transcripts in JSON or CSV format from the admin console.

## Revision history

| Version | Date | Change |
|---|---|---|
| 2.0 | 2026-01-26 | Annual review; merged data retention rules into this policy. |
| 1.3 | 2025-01-20 | Added customer-configurable redaction categories. |
