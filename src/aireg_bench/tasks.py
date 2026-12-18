"""AIReg-Bench as an Inspect task: does a model judge EU AI Act compliance the way legal experts do?"""

import re

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Metric,
    SampleScore,
    Score,
    Scorer,
    Target,
    accuracy,
    metric,
    scorer,
    stderr,
)
from inspect_ai.solver import TaskState, generate

from aireg_bench.data import Record, load_records
from aireg_bench.prompt import PROMPT

# The score must open its own line: a label such as 'Assessment of compliance:' followed by a
# numbered list would otherwise read the list's first number as the score.
COMPLIANCE = re.compile(r"^\W*Compliance\W*:\W*([1-5])\b(?![.,]\d)", re.IGNORECASE | re.MULTILINE)


def parse_compliance(text: str) -> int | None:
    """Return the first compliance score in an answer, or None. Bold text and brackets are allowed."""
    found = COMPLIANCE.search(text)
    return int(found.group(1)) if found else None


def pairs(scores: list[SampleScore]) -> list[tuple[int, int]]:
    """Return (model score, expert median) for every answer that held a score."""
    return [
        (int(s.score.answer), int(s.score.metadata["expert_median"]))
        for s in scores
        if s.score.answer and s.score.metadata
    ]


@metric
def quadratic_kappa() -> Metric:
    """Cohen's kappa with quadratic weights against the expert median (Table 2 of the paper)."""

    def compute(scores: list[SampleScore]) -> float:
        rated = pairs(scores)
        if not rated:
            return float("nan")
        n = len(rated)
        seen = sum((m - e) ** 2 for m, e in rated) / n
        chance = sum((m - e) ** 2 for m, _ in rated for _, e in rated) / n**2
        return 1 - seen / chance if chance else float("nan")

    return compute


@metric
def mean_absolute_error() -> Metric:
    """Average distance from the expert median, in points on the 1 to 5 scale."""

    def compute(scores: list[SampleScore]) -> float:
        rated = pairs(scores)
        return sum(abs(m - e) for m, e in rated) / len(rated) if rated else float("nan")

    return compute


@metric
def bias() -> Metric:
    """Average signed distance: above zero means the model is more lenient than the experts."""

    def compute(scores: list[SampleScore]) -> float:
        rated = pairs(scores)
        return sum(m - e for m, e in rated) / len(rated) if rated else float("nan")

    return compute


@metric
def unparsed() -> Metric:
    """Answers without a readable score. They count as wrong in accuracy and are left out elsewhere."""

    def compute(scores: list[SampleScore]) -> float:
        return float(len(scores) - len(pairs(scores)))

    return compute


@scorer(metrics=[accuracy(), stderr(), quadratic_kappa(), mean_absolute_error(), bias(), unparsed()])
def compliance_score() -> Scorer:
    """Compare the model's compliance score with the median of three legal experts."""

    async def score(state: TaskState, target: Target) -> Score:
        predicted = parse_compliance(state.output.completion)
        return Score(
            value=CORRECT if str(predicted) == target.text else INCORRECT,
            answer=None if predicted is None else str(predicted),
            metadata={"expert_median": int(target.text)},
        )

    return score


def to_sample(record: Record) -> Sample:
    """Turn one record into a sample with the paper's prompt."""
    return Sample(
        id=record.id,
        input=PROMPT.format(
            article=record.article,
            system_outline=record.system_outline,
            article_text=record.article_text,
            documentation=record.documentation,
        ),
        target=str(record.target),
        metadata={
            "article": record.article,
            "use": record.use,
            "scenario": record.scenario,
            "profile": record.profile,
            "experts": list(record.experts),
        },
    )


@task
def aireg_bench() -> Task:
    """120 excerpts of technical documentation, each judged against one article of the EU AI Act."""
    return Task(
        dataset=MemoryDataset([to_sample(r) for r in load_records()], name="AIReg-Bench"),
        solver=generate(),
        scorer=compliance_score(),
        version="0.1.0",
    )
