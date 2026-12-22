# Security Questionnaire Assistant: Product Doc

## 1. The problem

### Background

When Company A (the service provider) wants to sell its services to another, larger company, Company B (the customer), Company A's service often requires access to sensitive internal information belonging to Company B. To make sure that buying Company A's services does not put Company B's information at risk, customers often require, as a precondition for the deal, that Company A answer a security questionnaire. The questionnaire is meant to establish the standard to which Company A protects the sensitive information.

### How a questionnaire is answered today

The security lead receives a questionnaire from the sales team, sent by the customer as a condition for moving the deal forward. The sales team and the company's management are eager to sign the deal, so the security lead comes under pressure to send the answers back quickly, whether the pressure is heavy and direct or light and implicit. The security lead has to drop their other work and focus on the questionnaire.

The security lead goes through the questionnaire one question at a time. If they don't understand a question, they have to work out what it means. First they try on their own; then they will probably consult a colleague, if there is one to consult. If they still can't work out the question, alone or with help, they have to flag it and note what they didn't understand, so that the sales team can get an answer from the customer (Company B).

Once the security lead understands the question, in the best case they have previous questionnaires: they look for an answer they gave to a similar question in the past and adapt it as needed. If they can't find such an answer, or the question is one they haven't come across before, they have to search the company's documents and draft an answer for the questionnaire.

A typical questionnaire has between 100 and 300 such questions. Some are simple, and some are very complex. Answering a questionnaire typically takes 2 to 5 working days. For an employee doing this for the first time, it will almost certainly be closer to five days.

For a company that has to answer 20 such questionnaires a year, that comes to 40 to 100 working days of a security lead, who earns about 2,500 NIS gross per working day. By the rule of thumb that an employee costs the company about 125% of their gross salary, that is between 125,000 and 310,000 NIS a year.

### Why it hurts

The main pain is that this is a very expensive process in time, and therefore in money. The reasons:

1. **It requires scarce experts.** The professional nature of these questionnaires means that technical experts in the company (referred to from here on as the security lead) have to answer them. These are usually highly paid experts, and the time they spend on this task comes at the expense of their real job: protecting the company's information better.
2. **Terminology gaps cause rounds of corrections.** There are likely to be gaps in terminology between the people who write or review the questionnaire at Company B and the security lead. So answering such a questionnaire is likely to require several corrections and clarifications. Each of these takes a lot of the security lead's time, especially since they don't happen in one sitting.
3. **The load grows with the number of customers.** Since Company A aims to have many customers, many of whom have their own questionnaires, the security lead may find themselves spending a great deal of time on this task for different customers, at the expense of their regular work. It can also be tedious and frustrating, and wear down their motivation over time, which may lead them to leave, with a much higher cost of finding and training a replacement.
4. **Manual work leads to errors.** Doing this kind of task by hand can lead to errors over time. An error can delay the signing of a deal, cause the deal to fall through, or, in the worst case, create a commitment that Company A doesn't actually meet, leading later to a lawsuit and damage to its reputation, which would cost far more.
5. **The demand is expected to grow.** The prevailing assessment is that AI lets attackers use a much wider range of tools, in much less time. This means that Company B's need to make sure its information is protected will grow, and will require verification at ever shorter intervals. So the time security leads spend on tasks like this is expected to grow dramatically.

## 2. The users

1. **The security lead: the person who uses the tool.** The technical person responsible for information security in a software company of 50 to 300 employees. In larger companies, this is a team. For them, success means a significant reduction in the time spent answering these questionnaires, and with it a significant reduction in the frustration of a technical, repetitive task like this.
2. **The salesperson.** The person responsible for closing the deal with Company B. For them, success means getting faster and more consistent answers from the security lead, leading to deals closing sooner.
3. **The CEO.** The person who runs the company and is responsible for its revenue. For them, success means closing more deals, and spending less money on the security lead's time on a technical task like filling in a questionnaire, and on salespeople's time spent waiting for the security lead.

## 3. What the product does (and what it doesn't)

### 3.1 Purpose

The product is meant to be a helper tool for the security lead, with the aim of significantly reducing the time they need to provide high-quality answers to questionnaires.

### 3.2 How the product works

1. The product receives as input an Excel file\* containing the questions to be answered.
2. The product interprets each question and searches for relevant material only within its sources folder.\*\*
3. The product describes how it understood the question, and records this in a cell next to the question in the Excel file (column B, for example).
4. Based on the relevant material it found, the product drafts an answer to the question and writes it in a cell next to the question (column C).
5. In addition to the answer, the product writes in column D exactly which sources it used, and which passages from each source. To prevent hallucinations, the product runs a check at the end to verify that all the cited sources actually appear in the documents.
6. In column E, the product describes the strength of the answer, based on a formula it will be given, according to the type, number and recency of the sources. According to the answer's strength, the rows in the Excel file are colored on a scale that reflects how much the security lead needs to review the product's work. For example, an answer with weak support is colored dark red, a medium answer yellow, and a strong answer green.
7. In column F, the product adds gaps or possible weak points in its answer, for the security lead's attention when going through the file.

\* Based on the assumption that Excel is the most common way of sending security questionnaires, the product will first focus on this format.

\*\* A dedicated folder containing documents that describe the company's network setup, and previous questionnaires the company has answered.

### 3.3 How the security lead uses the product

1. The security lead receives the questionnaire as an Excel file and runs the product on it.
2. After receiving the new Excel file from the product, they go through the questions and answers.
3. In line with the policy agreed between the security lead and their managers, the security lead reviews in depth the questions that received an unsatisfactory answer.
4. The security lead gives final approval after their review. The product creates a new Excel file containing only the questions and answers columns, and the security lead sends the file to the sales team, to pass on to the customer.

### 3.4 What the product doesn't do

1. In the first stage, the product will not work with any format other than Excel.
2. The product is meant for the security lead only. It doesn't send anything to anyone other than them, so its output is always reviewed.
3. For a question where it found no relevant material, the product says so, and adds that a person needs to review it.
4. The product doesn't rewrite or decide anything about the company's security policy. It writes its answers based only on existing, clear policy.

### 3.5 Notes

1. The product will probably not dramatically reduce the security lead's working time in the first uses, because the first runs will require a lot of review and a manual pass over all the answers. As the security lead gains experience with the tool, and as more good questionnaires become available as sources for the product, answers will become faster and better.
2. The more the security lead (and their managers) trust the product, the more the security lead's working time on a questionnaire can be reduced, by defining fewer and fewer cases as requiring manual review.

## 4. Success metrics

### Main metric: the security lead's working time per questionnaire

- **Definition:** the amount of time the security lead needs to spend to fill in a questionnaire to a high standard.
- **Today:** 18–45 working hours to fill in a questionnaire to a high standard.
- **Target\*:** 4–9 working hours to fill in a questionnaire to a high standard.
- **How it's measured:** time is measured in working hours.
- **Where it's measured:** in a pilot, on new, real questionnaires.

\* After tuning the product on ten questionnaires.

### Performance metrics: are the product's outputs good?

#### Main

**Does the product draft good answers?**
- **Definition:** do the answers the product drafted meet the security lead's professional standard?
- **Today:** the answers meet the standard, but some answers are probably not good enough from time to time, depending on the security lead's workload and other personal factors.
- **Target:** at least 95% of the answers the product provides will need no changes by the security lead.
- **How it's measured:** the number of answers the security lead had to change, normalized to 100 questions.
- **Where it's measured:** during product tuning, and then in a pilot.

**Is the formula by which the product ranks the importance of reviewing answers accurate?**
- **Definition:** does the product correctly rank the questions that need the security lead's review, from the most important question down to questions that need no review at all?
- **Today:** there is no control over which questions need more attention.
- **Target:** the product will correctly rank the questions that need the security lead's review.
- **How it's measured:** during tuning only, the security lead ranks the questions the product flagged. This is used to give a score for each questionnaire, and to improve the product.
- **Where it's measured:** during product tuning.

**How much does running the product on a questionnaire cost?**
- **Definition:** the amount of money it cost to run the product on a questionnaire.
- **Today:** about 3,100 NIS for a working day of the security lead.
- **Target:** under $100 per run.
- **How it's measured:** checking the cost of the run.
- **Where it's measured:** during product tuning, and then in a pilot.

**Does the product cite relevant sources?**
- **Definition:** do the sources the product relies on when writing its answers support those answers?
- **Today:** when needed, the security lead searches for relevant sources by hand, but this information isn't saved anywhere.
- **Target:** for each answer, where possible, the product will give a number of sources that strongly support its answer.
- **How it's measured:** where they exist, each answer will have up to 5 sources, according to their strength (determined by a formula the product will be given).
- **Where it's measured:** during product tuning.

#### Secondary

**Does the product cite real sources?**
- **Definition:** is the product's answer based on real sources from the collection it was given?
- **Today:** when needed, the security lead searches for relevant sources by hand, but this information isn't saved anywhere.
- **Target:** answers based on real sources only.
- **How it's measured:** the number of invented sources the product originally gave for a questionnaire, normalized to 100 questions (questionnaires often contain more than 100 questions).
- **Where it's measured:** during product tuning.

**Does the product interpret the questions correctly?**
- **Definition:** did the product correctly understand the questions asked in the questionnaire?
- **Today:** the security lead goes through all the questions by hand, and has to work out some of them alone or with colleagues.
- **Target:** the product will interpret questions correctly with an accuracy of at least 98%.
- **How it's measured:** the number of questions misinterpreted in each questionnaire, normalized to 100 questions. Misinterpreted questions will be examined and used to improve the product.
- **Where it's measured:** during product tuning.

**Does the product list useful weak points?**
- **Definition:** do the points the product flags as weak points in its answers actually count as weak points in the security lead's view?
- **Today:** there is no review process that looks for weak points in the security lead's answers.
- **Target:** the product will flag weak points in its answers, where these are essential caveats to its answers, with an accuracy of 90%.
- **How it's measured:** during tuning only, the security lead will be asked about each answer the product gave whether it listed useful weak points, and whether any weak points were missing. The data will be used to give a score for this parameter for each questionnaire. Missing weak points will carry more weight than unnecessary ones.

### Guardrails: hard conditions that must be met

- The product will not give answers without supporting sources.
- The product will not give more than 5 answers that need correction per 100 questions it answered (substantive corrections, not stylistic or grammatical ones).
- The product will not cite invented sources.
- For every 100 answers the product gives, it will not give more than one answer that it ranked as strong and that needs correction.

**A general note on the target numbers:** these numbers were set as a first estimate, and will be tested along the way. The principle behind them is that the product must be highly reliable; otherwise the security lead will spend a lot of time checking its answers, and the product will lose its justification.

## 5. Risks

1. **The main risk** is that, as a result of using the new product, the customer receives a wrong answer that becomes a commitment the company doesn't meet. In an extreme scenario, this could lead to a lawsuit and damage to the company's reputation. This could happen for several reasons:
   1. **An answer that relies on certain sources, when other, more accurate sources contradict it.** To address this, a formula will be developed that weighs the strength of sources, for the product to use (see points 1 and 2 in section 6).
   2. **Some questions are marked as not needing review, and the security lead misses an error when reviewing the output.** To address this, see guardrail 4.
   3. **A wrong answer for any other reason** (misinterpreting the question, inventing sources, relying on irrelevant sources) **that the security lead misses.** Several control mechanisms address this: column B, which helps the security lead verify that the product understood the question correctly; an automatic check on every output that verifies the cited sources exist; and flagging answers with weak sources.

   Keeping to the metrics in this document, and building the product tuning stage properly, are expected to significantly reduce the likelihood of this risk materializing.

2. **A secondary risk** is that security leads will feel at first that the product doesn't save them time, but only demands extra effort from them. This risk can be prevented or contained by setting expectations, and possibly by defining a focused effort on tuning the product.

## 6. Open questions

1. **The answer strength formula:** exactly how source type, number of sources and recency combine into a strength level.
2. **Contradictory sources:** when a previous questionnaire and the current security policy disagree, which one wins?
3. **Other formats:** support for PDF files and online forms in later versions.
4. **Lowering the review threshold:** who decides when to lower it, and by what criteria?
5. **Target values:** the numbers were set as a first estimate, and will be calibrated along the way.
6. **Who pays for the product:** the CTO, the head of sales, or the CEO?
7. **Assumptions to check:** that Excel is the most common format; 100 to 300 questions per questionnaire; 2 to 5 working days per questionnaire; 20 questionnaires a year; a salary of 2,500 NIS per working day (flagged as high).
