FICTIONAL COMPANY. Created for a learning project.

# SuperFiction Ltd. — Information Security Policy

| Field | Value |
|---|---|
| Document ID | SF-POL-001 |
| Version | 3.1 |
| Owner | Head of Security |
| Approved by | Security Committee |
| Effective date | 2026-01-12 |
| Next review | 2027-01-12 |

## 1. Purpose and scope

### 1.1 Purpose
This policy sets the overall framework for protecting the information that SuperFiction Ltd. ("SuperFiction") creates, processes and stores, including the data of its customers. All other SuperFiction security policies build on this document.

### 1.2 Scope
This policy applies to all SuperFiction employees (approximately 150), contractors and interns, and to every system, cloud account and device used to process SuperFiction or customer data.

### 1.3 Business context
SuperFiction designs, deploys and hosts chatbots for business customers. In the course of this service, SuperFiction stores the conversation transcripts between its customers' chatbots and their end users, and sends conversation content to third-party large language model (LLM) providers for processing. The AI and Third-Party Model Providers Policy (SF-POL-006) governs the use of these providers.

### 1.4 Related policies
- SF-POL-002 Access Control Policy
- SF-POL-003 Encryption and Data Protection Policy
- SF-POL-004 Backup and Disaster Recovery Policy
- SF-POL-005 Incident Response Policy
- SF-POL-006 AI and Third-Party Model Providers Policy

## 2. Governance and roles

### 2.1 Roles and responsibilities
- **Head of Security:** owns this policy and the security program, and leads a security team of 3 engineers. Reports to the CTO.
- **Security Committee:** made up of the CTO, the Head of Security, the VP Engineering and the General Counsel. Meets quarterly to review risks, incidents and policy exceptions, and approves all security policies.
- **Data Protection Officer (DPO):** responsible for privacy compliance, including GDPR, and for handling data subject requests.
- **System owners:** named engineering managers responsible for the security of each Tier-1 system, as listed in section 2.3.
- **All personnel:** responsible for following this policy and reporting suspected security incidents as described in section 6.

### 2.2 Compliance and certifications
SuperFiction maintains a SOC 2 Type II report, renewed annually by an independent auditor, and an ISO/IEC 27001 certification. The current SOC 2 Type II report is available to customers under NDA on request.

### 2.3 Tier-1 systems
The following are designated Tier-1 systems, because they store or process Restricted data (as defined in section 3.2):
1. The production chatbot platform (AWS account `sf-prod`), including the conversation API.
2. The transcript store (Amazon Aurora PostgreSQL and Amazon S3).
3. The LLM gateway service, which sends requests to approved model providers.
4. The customer admin console.
5. The identity provider (Okta).

Changes to these systems require a peer-reviewed pull request and must pass automated security checks before deployment. These systems are subject to the stricter controls described in the Access Control Policy (SF-POL-002) and the Backup and Disaster Recovery Policy (SF-POL-004).

## 3. Data classification

### 3.1 Classification levels
All SuperFiction data is classified into one of four levels: Public, Internal, Confidential and Restricted. The data owner assigns the level; if no level is assigned, data is treated as Confidential.

### 3.2 Definitions
- **Public:** information approved for public release, such as marketing material and published documentation.
- **Internal:** information for use within SuperFiction, such as internal procedures and the company wiki.
- **Confidential:** business information whose disclosure could harm SuperFiction or a customer, such as contracts, source code and financial data.
- **Restricted:** customer chatbot conversation transcripts, end-user personal data, authentication secrets and encryption keys. Restricted data receives the highest level of protection.

### 3.3 Handling rules
Restricted data may be stored only in Tier-1 systems (section 2.3). It must not be copied to laptops, personal storage, email, chat tools or non-production environments. Test and staging environments use synthetic data only.

## 4. Security awareness and training

### 4.1 Training
All personnel complete security awareness training within their first 14 days and annually thereafter. Engineers additionally complete secure coding training annually. Completion is tracked in the HR system, and access is suspended for anyone more than 30 days overdue.

### 4.2 Phishing simulations
The security team runs phishing simulations quarterly. Employees who fail a simulation complete a short follow-up training module within 7 days.

## 5. Vulnerability management

### 5.1 Scanning
Production infrastructure and container images are scanned for vulnerabilities continuously using AWS Inspector. Dependencies in source code are scanned on every pull request using Snyk.

### 5.2 Remediation timelines
Vulnerabilities are fixed within the following timelines, counted from the date they are identified:
- Critical: 7 days
- High: 30 days
- Medium: 90 days
- Low: at the system owner's discretion

Exceptions to these timelines must be approved by the Head of Security and recorded in the risk register.

### 5.3 Penetration testing
An independent external firm performs a penetration test of the production chatbot platform and the customer admin console at least annually, and after any major architectural change. A summary of the latest results is available to customers under NDA.

## 6. Reporting and exceptions

### 6.1 Reporting security concerns
Personnel must report suspected security incidents immediately to the #security-incidents channel or to security@superfiction.example. Incidents are then handled as described in the Incident Response Policy (SF-POL-005).

### 6.2 Policy exceptions
Any exception to a SuperFiction security policy must be requested in writing, approved by the Head of Security, and reviewed by the Security Committee at its next quarterly meeting. Exceptions are valid for a maximum of 6 months.

## 7. Policy review
This policy and all related security policies are reviewed at least annually by their owners and approved by the Security Committee.

## Revision history

| Version | Date | Change |
|---|---|---|
| 3.1 | 2026-01-12 | Annual review; minor clarifications. |
| 3.0 | 2025-01-15 | Restructured; added Tier-1 systems list. |
