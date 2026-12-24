"""Generate the fictional past security questionnaire used as source data.

FICTIONAL COMPANY. Created for a learning project.

Writes data/sources/past_questionnaires/2025-brightwater-security-questionnaire.xlsx:
the questions a fictional customer (Brightwater Insurance) asked SuperFiction
in November 2025, and the answers SuperFiction gave at the time.

Run from the repository root, with the repo's .venv active:
    python 06-final-project/scripts/generate_past_questionnaire.py

The output path is resolved relative to this file, so it can also be run
from any other directory.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT = (
    PROJECT_DIR
    / "data"
    / "sources"
    / "past_questionnaires"
    / "2025-brightwater-security-questionnaire.xlsx"
)

# (ID, Category, Question, SuperFiction answer)
QUESTIONS = [
    # --- Governance and compliance ---
    ("Q1", "Governance",
     "Do you have a formally documented information security policy that is approved by management?",
     "Yes. SuperFiction maintains an Information Security Policy and a set of supporting policies "
     "(access control, encryption and data protection, backup and disaster recovery, incident response, "
     "and AI model providers). All policies are approved by our Security Committee."),
    ("Q2", "Governance",
     "How often are your security policies reviewed and updated?",
     "All security policies are reviewed at least annually by their owners and re-approved by the Security Committee."),
    ("Q3", "Governance",
     "Who is responsible for information security in your organization?",
     "Our Head of Security owns the security program and leads a team of 3 security engineers, reporting to the CTO. "
     "A Security Committee (CTO, Head of Security, VP Engineering and General Counsel) meets quarterly to review risks "
     "and approve policies. We also have a designated Data Protection Officer."),
    ("Q4", "Governance",
     "Which security certifications or third-party audit reports do you hold? Can you share them?",
     "We hold a SOC 2 Type II report, renewed annually by an independent auditor, and an ISO/IEC 27001 certification. "
     "The SOC 2 Type II report can be shared under NDA."),
    ("Q5", "Governance",
     "How do you classify the data you handle, and how is customer conversation data classified?",
     "We use four levels: Public, Internal, Confidential and Restricted. Customer chatbot transcripts and end-user "
     "personal data are classified as Restricted, our highest level, and may only be stored in designated production systems."),
    ("Q6", "Governance",
     "Do employees receive security awareness training?",
     "Yes. All personnel complete security awareness training within 14 days of joining and annually after that, and engineers "
     "complete annual secure coding training. We also run phishing simulations every quarter."),

    # --- Access control ---
    ("Q7", "Access control",
     "Is multi-factor authentication required for access to your systems?",
     "Yes. MFA is mandatory for all personnel on all systems, through Okta SSO. SMS-based MFA is not allowed, and administrators "
     "of production systems must use FIDO2 hardware security keys."),
    ("Q8", "Access control",
     "Which of your employees can access our chatbot conversation transcripts, and under what conditions?",
     "Only personnel in the Support Tier 2 and SRE roles. Every access must be linked to a support ticket or an active incident "
     "and is recorded in an audit log. On request, we can provide a report of our personnel's access to your transcripts."),
    ("Q9", "Access control",
     "How often do you review user access rights?",
     "Access to production (Tier-1) systems is reviewed quarterly by the system owners. Access to other systems is reviewed "
     "every six months."),
    ("Q10", "Access control",
     "How quickly is access removed when an employee leaves the company?",
     "All access is revoked within 4 hours of an employee's departure, through automated deprovisioning in Okta."),
    ("Q11", "Access control",
     "Do engineers have standing access to the production environment?",
     "No. Production access is granted just-in-time through AWS IAM Identity Center, for at most 8 hours, must be linked "
     "to a ticket, and is logged."),
    ("Q12", "Access control",
     "Does your admin console support SSO for our users?",
     "Yes. Customers can sign in to the admin console using SAML 2.0 SSO with their own identity provider. Alternatively, "
     "users can sign in with email and password, with MFA required."),

    # --- Backup and disaster recovery ---
    ("Q13", "Backup and DR",
     "Are backups encrypted and stored in a separate location?",
     "Yes. Backups are encrypted with AES-256 using AWS KMS keys and are copied to a second AWS region (Frankfurt), into a "
     "separate AWS account that production engineers cannot access."),
    ("Q14", "Backup and DR",
     "How long are backups retained?",
     "Backups of production systems are retained for 14 days and are then deleted automatically."),
    ("Q15", "Backup and DR",
     "Do you test restoring data from backups?",
     "Yes. Our SRE team performs a restore test of the production database and a sample of transcript data every quarter, "
     "and records the results."),
    ("Q16", "Backup and DR",
     "Do you have a disaster recovery plan, and how often is it tested?",
     "Yes. Our disaster recovery plan covers restoring the service in our secondary region (Frankfurt). We perform a full "
     "failover test twice a year, and a summary is available under NDA."),

    # --- Encryption and data protection ---
    ("Q17", "Encryption",
     "Is our data encrypted at rest? Which algorithm do you use?",
     "Yes. All Confidential and Restricted data, including transcripts, databases and backups, is encrypted at rest using AES-256."),
    ("Q18", "Encryption",
     "Is data encrypted in transit?",
     "Yes. We use TLS 1.2 or higher for all traffic over public networks, and TLS 1.0 and 1.1 are disabled. Traffic between "
     "internal services is also encrypted."),
    ("Q19", "Encryption",
     "How do you manage encryption keys?",
     "Keys are managed in AWS KMS and rotated automatically every 12 months. Key administration is limited to our SRE and "
     "security teams, and all key usage is logged in AWS CloudTrail."),
    ("Q20", "Data protection",
     "Where is our data stored geographically?",
     "Customer data is stored in the AWS eu-west-1 (Ireland) region, with backups in eu-central-1 (Frankfurt). Customer data "
     "is not stored outside the European Union."),
    ("Q21", "Data protection",
     "How long do you keep chatbot conversation transcripts? Can we change this?",
     "By default, transcripts are kept for 90 days and then deleted automatically. You can set a retention period anywhere "
     "between 30 and 365 days in the admin console, and delete individual transcripts at any time."),
    ("Q22", "Data protection",
     "What happens to our data when our contract ends?",
     "All of your data is deleted from production systems within 30 days of the end of the contract. Before that, you can export "
     "your transcripts in JSON or CSV format. On request, our DPO provides a signed confirmation of deletion."),
    ("Q23", "Data protection",
     "Do you mask or redact personal information in conversations?",
     "Yes. An automated redaction service masks payment card numbers, national ID numbers, email addresses and phone numbers "
     "before transcripts are stored. You can enable additional redaction categories in the admin console."),

    # --- Incident response ---
    ("Q24", "Incident response",
     "Do you have a documented incident response process?",
     "Yes. Our Incident Response Policy defines four severity levels (SEV1 to SEV4), a 24/7 on-call rotation through PagerDuty, "
     "and five response phases: identification, containment, eradication, recovery and post-incident review."),
    ("Q25", "Incident response",
     "How quickly will you notify us of a security breach affecting our data?",
     "We will notify your designated security contact within 48 hours of confirming a breach affecting your data, and send "
     "updates at least every 24 hours until the incident is resolved."),
    ("Q26", "Incident response",
     "How long do you retain security logs?",
     "Security logs are retained in our SIEM for 12 months, and cannot be changed or deleted by the engineers whose actions they record."),

    # --- Vulnerability management ---
    ("Q27", "Vulnerability management",
     "Do you perform penetration testing? How often?",
     "Yes. An independent external firm tests our chatbot platform and admin console at least once a year, and after major "
     "architectural changes. A summary of results is available under NDA."),
    ("Q28", "Vulnerability management",
     "What are your timelines for fixing vulnerabilities?",
     "Critical vulnerabilities are fixed within 7 days, High within 30 days, and Medium within 90 days of identification."),

    # --- AI and third-party model providers ---
    ("Q29", "AI and model providers",
     "Which third-party AI/LLM providers process our data, and is our data used to train their models?",
     "We use models only through Amazon Bedrock and Azure OpenAI Service, in EU regions. Our contracts with these providers "
     "prohibit using customer data to train or improve their models, and require zero data retention of prompts and outputs. "
     "We also never use your transcripts to train models ourselves without your written opt-in."),
    ("Q30", "AI and model providers",
     "How do you protect against prompt injection and data leakage through the chatbot?",
     "All model requests pass through our LLM gateway, which redacts personal data before sending, filters inputs for known "
     "prompt injection patterns, and filters outputs for leaked system prompts and personal data. Every model change must pass "
     "an automated evaluation suite including prompt injection, jailbreak and data leakage tests."),
]


def build_workbook() -> Workbook:
    wb = Workbook()

    ws = wb.active
    ws.title = "Questionnaire"
    headers = ["ID", "Category", "Question", "SuperFiction Answer"]
    ws.append(headers)
    for row in QUESTIONS:
        ws.append(row)

    header_fill = PatternFill("solid", fgColor="1F3864")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center")
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    for col, width in zip("ABCD", (6, 22, 60, 90)):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"

    about = wb.create_sheet("About")
    about_rows = [
        ("Note", "FICTIONAL COMPANY. Created for a learning project."),
        ("Vendor", "SuperFiction Ltd."),
        ("Customer", "Brightwater Insurance (fictional)"),
        ("Questionnaire", "Vendor Security Assessment"),
        ("Answered on", "2025-11-18"),
        ("Answered by", "Head of Security, SuperFiction"),
    ]
    for row in about_rows:
        about.append(row)
    for cell in about["A"]:
        cell.font = Font(bold=True)
    about.column_dimensions["A"].width = 16
    about.column_dimensions["B"].width = 60

    return wb


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    build_workbook().save(OUTPUT)
    print(f"Wrote {len(QUESTIONS)} questions to {OUTPUT}")


if __name__ == "__main__":
    main()
