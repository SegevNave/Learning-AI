FICTIONAL COMPANY. Created for a learning project.

# SuperFiction Ltd. — Incident Response Policy

| Field | Value |
|---|---|
| Document ID | SF-POL-005 |
| Version | 2.1 |
| Owner | Head of Security |
| Approved by | Security Committee |
| Effective date | 2026-02-16 |
| Next review | 2027-02-16 |

## 1. Purpose and scope

### 1.1 Purpose
This policy defines how SuperFiction detects, responds to, and learns from security incidents.

### 1.2 Scope
This policy applies to all security incidents affecting SuperFiction systems or data, including incidents at subprocessors such as LLM providers that affect SuperFiction customer data.

### 1.3 Definitions
- **Security incident:** an event that threatens the confidentiality, integrity or availability of SuperFiction systems or data.
- **Data breach:** a confirmed security incident in which customer data has been accessed, disclosed, changed or destroyed without authorization.

## 2. Roles

### 2.1 Incident Commander
For every SEV1 and SEV2 incident, an Incident Commander is assigned from the security team or the senior SRE on-call. The Incident Commander leads the response and decides on escalation.

### 2.2 Incident response team
The core team includes the Incident Commander, the on-call SRE, the Head of Security, and, for data breaches, the DPO and the General Counsel.

## 3. Severity levels

| Level | Description | Response time |
|---|---|---|
| SEV1 | Confirmed data breach, or full outage of the production chatbot platform | 15 minutes, 24/7 |
| SEV2 | Suspected data breach, or major loss of functionality | 1 hour, 24/7 |
| SEV3 | Contained security issue with no customer impact | 1 business day |
| SEV4 | Minor issue or policy violation | 5 business days |

## 4. Detection and on-call

### 4.1 On-call
The security team and the SRE team each maintain a 24/7 on-call rotation managed through PagerDuty.

### 4.2 Detection
Alerts are generated from AWS GuardDuty, the SIEM (Datadog Cloud SIEM), and anomaly detection on the LLM gateway. Alerts on these systems are routed to the on-call engineer through PagerDuty.

## 5. Response process

### 5.1 Phases
Incidents are handled in five phases: identification, containment, eradication, recovery, and post-incident review.

### 5.2 Customer notification
If a data breach affects a customer's data, SuperFiction notifies the customer's designated security contact within 48 hours of confirming the breach. The notification includes the nature of the breach, the data affected, and the steps taken. Updates are sent at least every 24 hours until the incident is resolved.

### 5.3 Regulatory notification
Where SuperFiction is required to notify a supervisory authority under GDPR, the DPO does so within 72 hours of becoming aware of the breach.

### 5.4 Evidence
Evidence is preserved in a dedicated, access-restricted S3 bucket for at least 2 years after an incident is closed.

## 6. Logging

### 6.1 What is logged
Authentication events, administrative actions, access to customer transcripts, API calls to AWS (CloudTrail) and requests through the LLM gateway (metadata only, without conversation content) are logged centrally.

### 6.2 Log retention
Logs are retained in the SIEM for 12 months. Logs cannot be changed or deleted by the engineers whose actions they record.

## 7. Post-incident review

### 7.1 Post-mortems
A written post-mortem is completed within 10 business days of resolving every SEV1 and SEV2 incident. Action items are tracked to completion and reviewed by the Security Committee.

### 7.2 Exercises
The incident response team runs a tabletop exercise at least annually. At least one scenario each year involves a model provider incident or prompt injection attack.

## Revision history

| Version | Date | Change |
|---|---|---|
| 2.1 | 2026-02-16 | Annual review; added model-provider scenario to exercises. |
| 2.0 | 2025-02-12 | Moved SIEM to Datadog Cloud SIEM. |
