# AIReg-Bench for Inspect

How well does a language model judge whether an AI system meets the EU AI Act? This repository runs
[AIReg-Bench](https://arxiv.org/abs/2510.01474v3) in [Inspect](https://inspect.aisi.org.uk/).

The model reads one excerpt of technical documentation and one article of the Act (9, 10, 12, 14 or 15) and gives a
compliance score from 1 to 5. The score is compared with the median of three legal experts. There are 120 samples.

**The benchmark uses the AI Act as published in 2024** (Regulation (EU) 2024/1689). Regulation (EU) 2026/1744 has since
deleted Article 10(5) and moved its content to a new Article 4a. Of the 24 Article 10 excerpts, 12 name that paragraph by
number. The expert scores refer to the 2024 text, so we keep the authors' article text as it is.

## Run it

```bash
uv sync
uv run inspect eval src/aireg_bench/tasks.py --model openai/gpt-6-luna
```

The first run downloads the authors' files at one fixed commit and checks them against a checksum.

## What it reports

| Metric | Meaning |
|:-|:-|
| `quadratic_kappa` | Agreement with the expert median, quadratic weights. The main number of the paper. 0 is chance, 1 is full agreement. |
| `accuracy` | Share of samples with exactly the expert median. Always answering 5 already gives 0.292. |
| `mean_absolute_error` | Average distance from the expert median, in points. |
| `bias` | Average signed distance. Above zero means more lenient than the experts. |
| `unparsed` | Answers without a readable score. They count as wrong in `accuracy` and are left out of the other metrics. |

## Checked against the paper

`uv run pytest` sends the published answers of the paper's ten models through this scorer. Agreement (Table 2) and exact
match (Table 3) come out as printed, for all ten. No model is called.

## Two full runs

Both models ran once on all 120 samples on 16 December 2026, with their standard thinking setting, at commit `b93dfae`.
The full logs are in `runs/`. To read them: `uv run inspect view --log-dir runs`.

| | Claude Haiku 5.5 | GPT-6 Luna | Always answering 5 |
|:-|:-|:-|:-|
| Agreement with the expert median | 0.753 (95% range 0.700 to 0.795) | 0.748 (95% range 0.691 to 0.793) | 0 |
| Exactly the expert median | 29.2% | 35.0% | 29.2% |
| Average distance, in points | 0.75 | 0.69 | 1.78 |
| Excerpts the experts scored 1 or 2 that the model scored 4 or 5 | 0 of 44 | 0 of 44 | 44 of 44 |

Both models are stricter than the experts: each gave a 5 only once, while the expert median is 5 on 35 excerpts. The two
ranges overlap almost completely, so these runs do not show which model is better.

## Read the score with care

- The experts disagree with each other: the paper reports an agreement of 0.651 between them and calls it moderate.
- A model wrote the 120 excerpts, and they describe invented systems. A good score says nothing about a real firm.
- We changed nothing in the prompt. Our parser also accepts a score in bold text, which the original script does not.
- The excerpts and the expert scores have been public since the paper came out. A model may have seen them in training.
- Nothing here is legal advice or evidence of compliance with any law.

## Licences

Code: MIT. The prompt and the data belong to the AIReg-Bench authors, see `NOTICE`.

Keled · Software and AI engineering · https://keled.de
