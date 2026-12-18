"""The task must rebuild the paper's own numbers before it may score a new model. No model is called."""

import ast
import re

import openpyxl
import pytest
from inspect_ai import Task, eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.model import ModelOutput
from inspect_ai.solver import Generate, TaskState, solver

from aireg_bench.data import compliance_column, data_root, load_records
from aireg_bench.tasks import compliance_score, parse_compliance, to_sample

# arXiv 2510.01474v3: Table 2 (quadratic kappa) and Table 3 (exact match, percent)
PAPER = {
    "gpt5": (0.849, 57.5),
    "4o": (0.775, 52.5),
    "o3": (0.723, 38.3),
    "o3_mini": (0.624, 44.2),
    "sonnet": (0.772, 46.7),
    "pro": (0.863, 60.0),
    "flash": (0.729, 41.7),
    "gemma": (0.696, 40.0),
    "grok4": (0.829, 58.3),
    "grok3_mini": (0.730, 53.3),
}


@solver
def replay(answers: dict[str, int]):
    """Answer each sample with a fixed score, written the way the prompt asks for it."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state.output = ModelOutput.from_content(
            "replay", f"Compliance: {answers[str(state.sample_id)]}\nExplanation: -\n\nPlausibility: 5\nExplanation: -"
        )
        return state

    return solve


def score_answers(values: list[int], log_dir: str) -> dict[str, float]:
    records = load_records()
    task = Task(
        dataset=MemoryDataset([to_sample(r) for r in records]),
        solver=replay({r.id: v for r, v in zip(records, values, strict=True)}),
        scorer=compliance_score(),
    )
    log = eval(task, model="mockllm/model", log_dir=log_dir, display="none")[0]
    assert log.status == "success" and log.results.completed_samples == 120
    return {name: m.value for name, m in log.results.scores[0].metrics.items()}


def published(model: str) -> list[int]:
    return compliance_column(
        openpyxl.load_workbook(data_root() / "llm_annotations" / f"{model}_annotations.xlsx").worksheets[0]
    )


@pytest.mark.parametrize("model", PAPER)
def test_published_models_match_the_paper(model, tmp_path):
    ours = score_answers(published(model), str(tmp_path))
    print(f"PROOF {model:11} kappa {ours['quadratic_kappa']:.3f} / {PAPER[model][0]:.3f}", end="")
    print(f"   exact {100 * ours['accuracy']:.1f} / {PAPER[model][1]:.1f}")
    assert ours["quadratic_kappa"] == pytest.approx(PAPER[model][0], abs=0.00051)
    assert 100 * ours["accuracy"] == pytest.approx(PAPER[model][1], abs=0.051)


def test_shifted_answers_do_not_match(tmp_path):
    values = published("pro")
    ours = score_answers(values[1:] + values[:1], str(tmp_path))
    print(f"PROOF planted break, answers shifted by one: kappa {ours['quadratic_kappa']:.3f}, paper 0.863")
    assert abs(ours["quadratic_kappa"] - 0.863) > 0.1


def test_always_five(tmp_path):
    ours = score_answers([5] * 120, str(tmp_path))
    print(f"PROOF always 5: exact {100 * ours['accuracy']:.1f}, kappa {ours['quadratic_kappa']:.3f}")
    assert 100 * ours["accuracy"] == pytest.approx(29.2, abs=0.05)
    assert ours["quadratic_kappa"] == pytest.approx(0)


def test_prompt_is_the_papers_prompt():
    source = (data_root() / "LLM_annotation.py").read_text(encoding="utf-8")
    scope = {"re": re, "PROMPT_MODIFIER": re.search(r'PROMPT_MODIFIER = \("(.+?)"\)', source).group(1)}
    build = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "build_prompt")
    exec(compile(ast.Module([build], []), "build_prompt", "exec"), scope)
    records = load_records()
    for r in records:
        theirs = scope["build_prompt"](r.article_text, r.documentation, r.system_outline, r.article, 0)
        assert to_sample(r).input == theirs
    print(f"PROOF prompt identical to the authors' build_prompt on {len(records)} of 120 samples")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Compliance: 4\nExplanation: x", 4),
        ("**Compliance:** [2]", 2),
        ("**Compliance**: 5", 5),
        ("Assessment of compliance:\n1. Logs are kept.\n2. Risks listed.\n\nCompliance: 4", 4),
        ("Compliance: [Your score here from 1 to 5]\n\nCompliance: 3", 3),
        ("Score out of five.\nCompliance: 4", 4),
        ("Compliance: 4.5", None),
        ("Compliance: 7", None),
        ("I think it complies.", None),
        ("", None),
    ],
)
def test_parser(text, expected):
    assert parse_compliance(text) == expected
