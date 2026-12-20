from typing import Literal

import anthropic
from pydantic import BaseModel, Field


class ProductAnalysis(BaseModel):
    product_name: str
    intended_use: str
    makes_clinical_decision: bool = Field(
        description="True if the software's output determines or changes a patient's "
        "diagnosis, treatment, or order of care, even when a clinician reviews it. "
        "False if it only displays, stores, or reminds."
    )
    likely_risk_level: Literal["low", "medium", "high"] = Field(
        description="Based on the worst realistic harm if the software is wrong, "
"taking into account whether a clinician independently reviews every case: "
"low = inconvenience only; medium = delayed or suboptimal care, or serious harm "
"that a clinician's review is likely to catch; high = serious injury or death "
"is possible without a clinician catching it."
    )
    reasoning: str


client = anthropic.Anthropic()

products = [
    {
        "description": "DoseRight is a mobile app for nurses in pediatric wards. "
        "The nurse enters the child's weight and the drug name, and the app calculates the dose to give.",
        "expected_clinical": True,
        "expected_risk": "high",
    },
    {
        "description": "PillPal sends patients a phone reminder at the times their doctor set "
        "for taking their medication. It does not suggest or change doses.",
        "expected_clinical": False,  # ← your call: True or False?
        "expected_risk": "low",      # ← your call: "low", "medium" or "high"?
    },
    {
        "description": "StepCount counts daily steps and shows weekly activity charts "
        "to encourage users to stay active.",
        "expected_clinical": False,
        "expected_risk": "low",
    },
    {
        "description": "LungScan AI reads chest X-rays in the emergency department and flags "
        "suspected pneumonia, so radiologists review those images first.",
        "expected_clinical": True,
        "expected_risk": "medium",
    },
    {
        "description": "SymptomCheck lets the public describe their symptoms in a chat, "
        "and suggests whether to see a doctor today, book a routine appointment, or rest at home.",
        "expected_clinical": True,
        "expected_risk": "high",
    },
]

for product in products:
    response = client.messages.parse(
        model="claude-haiku-5-5",
        max_tokens=2000,
        messages=[
            {
                "role": "user",
                "content": (
                    "Analyze this medical software product for a regulatory first look. "
                    "Keep the reasoning to two sentences.\n\n"
                    f"<product_description>{product['description']}</product_description>"
                ),
            }
        ],
        output_format=ProductAnalysis,
    )

    if response.stop_reason != "end_turn":
        print("Stopped early:", response.stop_reason)
        continue

    result = response.parsed_output
    clinical_ok = result.makes_clinical_decision == product["expected_clinical"]
    risk_ok = result.likely_risk_level == product["expected_risk"]

    print(f"\n{result.product_name}")
    print(f"  Clinical decision: {result.makes_clinical_decision}  (expected {product['expected_clinical']}) {'✓' if clinical_ok else '✗'}")
    print(f"  Risk level: {result.likely_risk_level}  (expected {product['expected_risk']}) {'✓' if risk_ok else '✗'}")
    print(f"  Reasoning: {result.reasoning}")