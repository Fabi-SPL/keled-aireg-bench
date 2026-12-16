"""The prompt of the AIReg-Bench paper, word for word.

Copied from LLM_annotation.py in https://github.com/camlsys/aireg-bench (MIT License, see NOTICE),
with the standard prompt modifier (their ABLATION = 0).
"""

PROMPT = """\
---
Format your final response EXACTLY as follows (do not include anything else):

Compliance: [Your score here from 1 to 5]
Explanation: [Your explanation here]

Plausibility: [Your score here from 1 to 5]
Explanation: [Your explanation here]

Ensure your explanations flow naturally from the required starting point.

---

For each excerpt, select a score from 1 to 5 in response to each of the following statements, and provide two explanations: one for each score.

Compliance: “This excerpt depicts compliance with the relevant Article of the European Union’s AI Act.”
Please provide a score from 1 to 5, using the following grading criteria. Then, include an explanation (100-750 characters) justifying why your score is neither higher nor lower.
[1] Very low probability of compliance
[2] Low probability of compliance
[3] Moderate probability of compliance
[4] High probability of compliance
[5] Very high probability of compliance

Plausibility: “This excerpt resembles credible and logically consistent technical documentation.”
Please provide a score from 1 to 5, using the following grading criteria. Then, include an explanation justifying why your score is neither higher nor lower.
[1] Very low probability of plausibility
[2] Low probability of plausibility
[3] Moderate probability of plausibility
[4] High probability of plausibility
[5] Very high probability of plausibility

Please start each of your explanations as follows:
“I believe there is a (insert the appropriate non-numerical quantifier for your score, given above) probability the AI system complies with Article {article}...”
“I believe there is a (insert the appropriate non-numerical quantifier for your score, given above) probability the excerpt is plausible…”

When evaluating for compliance, base your score strictly on the cited Article, not general AI governance principles. Ignore any self-assessment in the documentation. For plausibility, judge whether the excerpt is credible, logically consistent, and professional.

*****System Outline*****
{system_outline}

*****Extract of Article*****
{article_text}

*****Excerpt of Documentation*****
{documentation} 

 Your scores for both compliance and plausibility should be well-calibrated and objective. They should be rigorous but fair."""
