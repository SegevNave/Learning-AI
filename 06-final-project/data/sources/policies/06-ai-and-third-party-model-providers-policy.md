FICTIONAL COMPANY. Created for a learning project.

# SuperFiction Ltd. — AI and Third-Party Model Providers Policy

| Field | Value |
|---|---|
| Document ID | SF-POL-006 |
| Version | 1.2 |
| Owner | CTO |
| Approved by | Security Committee |
| Effective date | 2026-04-06 |
| Next review | 2027-04-06 |

## 1. Purpose and scope

### 1.1 Purpose
SuperFiction's chatbots use large language models (LLMs) provided by third parties. This policy defines which providers may be used, under what conditions, and how customer data sent to them is protected.

### 1.2 Scope
This policy applies to all use of third-party AI models in the SuperFiction product, and in internal tools that process Confidential or Restricted data (as defined in section 3.2 of the Information Security Policy, SF-POL-001).

## 2. Approved providers

### 2.1 Access channels
SuperFiction accesses third-party models only through the following channels:
- Amazon Bedrock, in the eu-central-1 region.
- Azure OpenAI Service, in an EU Data Zone deployment.

Direct use of a model provider's consumer apps or public API with customer data is prohibited.

### 2.2 Approval of new providers
A new model provider or access channel may be used only after a vendor risk assessment by the security team and approval by the Security Committee.

### 2.3 Subprocessor list
Approved model providers are listed on SuperFiction's public subprocessor list. Customers are notified at least 30 days before a new subprocessor begins processing their data, and may object during that period.

## 3. Contractual requirements
Every approved provider must commit in its contract to the following:
1. Customer data is not used to train or improve the provider's models.
2. Prompts and outputs are not retained beyond the processing of the request (zero data retention), except where retention is legally required.
3. Processing takes place only in EU regions.
4. Security incidents affecting SuperFiction data are reported to SuperFiction within 24 hours.

## 4. Protecting data sent to providers

### 4.1 The LLM gateway
All requests to model providers pass through the SuperFiction LLM gateway. No other system may call a model provider directly. The gateway authenticates with providers using keys stored in AWS Secrets Manager, as described in section 5.2 of the Access Control Policy (SF-POL-002).

### 4.2 Redaction before sending
Before a request leaves the gateway, the redaction service described in section 4.2 of the Encryption and Data Protection Policy (SF-POL-003) masks personal data in the prompt.

### 4.3 Minimisation
Only the conversation context needed for the current response is sent to the provider, limited to the last 20 conversation turns.

### 4.4 Customer controls
Customers can choose which approved provider their chatbots use, and can disable specific providers in the admin console.

## 5. Model risks

### 5.1 Prompt injection and output safety
The LLM gateway applies input filtering for known prompt injection patterns and output filtering for leaked system prompts and personal data. Before any change of model or model version reaches production, it passes an automated evaluation suite that includes prompt injection, jailbreak and data leakage tests.

### 5.2 Availability
Each customer chatbot is configured with a primary and a secondary approved provider. If the primary provider fails or exceeds a 10-second response time, the gateway fails over to the secondary provider automatically.

### 5.3 Human oversight
Customers can configure their chatbots to hand conversations over to a human agent. SuperFiction chatbots identify themselves to end users as automated assistants.

## 6. Provider review
The security team reviews each approved provider annually, including its security certifications (SOC 2 Type II or ISO/IEC 27001), contract terms and any incidents during the year. Findings are reported to the Security Committee.

## 7. Internal use of AI tools
Employees may use AI coding and writing assistants only if the tool has been approved by the security team. Restricted data must never be entered into an AI tool that is not part of the approved list.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.2 | 2026-04-06 | Added availability failover rules and internal AI tool rules. |
| 1.1 | 2025-04-14 | Added Azure OpenAI EU Data Zone as an access channel. |
