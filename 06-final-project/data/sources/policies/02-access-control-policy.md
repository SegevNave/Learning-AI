FICTIONAL COMPANY. Created for a learning project.

# SuperFiction Ltd. — Access Control Policy

| Field | Value |
|---|---|
| Document ID | SF-POL-002 |
| Version | 2.2 |
| Owner | Head of Security |
| Approved by | Security Committee |
| Effective date | 2026-02-02 |
| Next review | 2027-02-02 |

## 1. Purpose and scope

### 1.1 Purpose
This policy defines how access to SuperFiction systems and data is granted, reviewed and removed.

### 1.2 Scope
This policy applies to all personnel and to all SuperFiction systems, with stricter requirements for the Tier-1 systems listed in section 2.3 of the Information Security Policy (SF-POL-001).

## 2. Principles

### 2.1 Least privilege
Access is granted at the minimum level needed for a person's role, and only for as long as it is needed.

### 2.2 Role-based access control
Access is assigned through predefined roles (for example, "Support Tier 1", "Support Tier 2", "Backend Engineer", "SRE"), not to individuals directly. Each role's permissions are documented and owned by a named manager.

### 2.3 Segregation of duties
No single person may both write and approve a change to a Tier-1 system. Production deployments require approval from a second engineer.

## 3. Authentication

### 3.1 Single sign-on
All SuperFiction applications are accessed through Okta single sign-on (SSO). Applications that do not support SSO require a Head of Security exception, as described in section 6.2 of the Information Security Policy.

### 3.2 Multi-factor authentication
Multi-factor authentication (MFA) is mandatory for all personnel on all systems. SMS-based MFA is not permitted. Personnel with administrative access to Tier-1 systems must use FIDO2 hardware security keys (YubiKey).

### 3.3 Passwords
Where passwords are used, they must be at least 14 characters long. Passwords are not required to be rotated periodically, but must be changed immediately if compromise is suspected. Personnel store passwords in the company password manager (1Password).

### 3.4 Sessions
Sessions in the customer admin console and internal tools time out after 15 minutes of inactivity. Okta sessions expire after 12 hours.

### 3.5 Customer access to the admin console
Customers access the SuperFiction admin console using either SAML 2.0 SSO with their own identity provider or email and password with mandatory MFA.

## 4. Access lifecycle

### 4.1 Granting access
Access requests are submitted through the IT ticketing system and must be approved by the requester's manager and by the owner of the system. Access to Tier-1 systems also requires approval from the security team.

### 4.2 Production access
Engineers do not have standing access to the production environment. Production access is granted just-in-time through AWS IAM Identity Center for a maximum of 8 hours, must be linked to a ticket, and is logged.

### 4.3 Access to customer transcripts
Access to customer conversation transcripts (Restricted data) is limited to the Support Tier 2 and SRE roles. Each access must be linked to a customer support ticket or an active incident, and every access is recorded in an audit log. Customers can request a report of SuperFiction personnel access to their transcripts.

### 4.4 Access reviews
System owners review all user access to Tier-1 systems quarterly, and all other systems semi-annually. Access that is no longer needed is removed within 5 business days of the review.

### 4.5 Role changes and offboarding
When personnel change roles, access that is no longer needed is removed within 5 business days. When personnel leave SuperFiction, all access is revoked within 4 hours of their departure, through automated deprovisioning in Okta.

## 5. Privileged access

### 5.1 Administrative accounts
Administrative access is performed through separate named admin accounts, never shared accounts. The AWS root account credentials are stored in a sealed vault and used only in emergencies, with use triggering an immediate alert to the security team.

### 5.2 Service accounts and secrets
Service credentials and API keys, including keys for model providers, are stored in AWS Secrets Manager and rotated every 90 days.

## 6. Logging and monitoring of access
All authentication events and access to Tier-1 systems are logged centrally and retained as described in section 6.2 of the Incident Response Policy (SF-POL-005).

## Revision history

| Version | Date | Change |
|---|---|---|
| 2.2 | 2026-02-02 | Annual review; clarified transcript access roles. |
| 2.1 | 2025-02-10 | Added FIDO2 key requirement for administrators. |
