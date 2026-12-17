# Personalized Task Manager with Mental Health Integration

**An AI-assisted planner that combines task estimation, priority classification and wellbeing-aware scheduling.**  
Graduation project · Computer Science · Python / Streamlit

![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![ML](https://img.shields.io/badge/ML-scikit--learn-F7931E)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B)
![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57)

## Motivation

Planning is more than making a to-do list. People must estimate how long a task will take, decide what matters most, and fit their work around existing commitments and changing energy levels. This project explores how machine learning and rule-based scheduling can support those decisions in one local application.

## Features

| Module | What it does |
|---|---|
| Task dashboard | Create, track and organize tasks; review priorities, workload and actual completion time |
| ML predictions | Estimate duration and categorize priority as High, Medium or Low |
| Smart scheduling | Search open windows around existing tasks, commitments, availability and deadlines; suggest up to three candidate slots |
| Task splitting | Divide longer tasks into manageable chunks and track subtasks |
| Mood tracker | Log mood, energy, stress and sleep; visualize patterns |
| Fixed blocks | Configure recurring or date-specific commitments, sleep and productive hours |
| Weekly overview | Review scheduled tasks and commitments; export the week as PDF or PNG |

## Architecture

```mermaid
flowchart TD
    U[Streamlit interface] --> P[Task features]
    P --> D[Duration ensemble]
    P --> C[Priority decision tree]
    D --> C
    D --> S[Rule-based scheduler]
    C --> S
    U <--> DB[(Local SQLite)]
    DB --> S
    S --> U
    U --> T[Task splitting and flow]
    T --> DB
    DB --> W[Weekly schedule and exports]
```

The duration and priority models do **not** use mood or sleep as input features. Mood and energy enter the separate scheduling heuristic, rather than retraining or modifying ML predictions.

## Machine learning methodology

**Dataset construction.** The original pipeline generates 8,000 synthetic examples by sampling MS-LaTTE task titles, mapping categories, creating difficulty/importance and deadline attributes, and sampling calibrated duration distributions. Task-level duration and priority targets are generated rather than observed. See [data provenance](data/README.md).

**Duration regression.** Fifteen numerical features and one categorical feature capture title length, keyword flags, action/research/creation indicators, category, difficulty, importance and time until due. Categories are one-hot encoded.

| Estimator | Configuration | Weight |
|---|---|---:|
| Random Forest | 300 trees | 55% |
| Gradient Boosting | 250 estimators, learning rate 0.05 | 30% |
| Extra Trees | 200 trees | 15% |

The weighted prediction is bounded by learned category/global percentile caps at runtime.

**Priority classification.** A balanced decision tree (maximum depth 5, minimum leaf size 5) uses importance, time until due, predicted duration, three keyword flags and category. Priority targets follow the synthetic labeling rules with label noise.

## Evaluation

Recomputed on the exact archived synthetic dataset and saved artifacts, using the original 80/20 split (1,600 held-out rows, seed 42). Priority metrics are weighted by class support. These are synthetic-data results, not proof of performance on real users.

| Duration metric | Result |
|---|---:|
| Ensemble MAE | 33.66 min |
| Mean baseline MAE | 33.16 min |
| Median baseline MAE | 31.62 min |
| RMSE | 44.88 min |
| R² | 0.006 |

The ensemble does **not** outperform the simple mean or median baselines on this split. More representative observed completion-time data is needed.

| Priority metric | Result |
|---|---:|
| Accuracy | 96.19% |
| Weighted precision | 96.19% |
| Weighted recall | 96.19% |
| Weighted F1 | 96.18% |

![Priority confusion matrix, 1600 synthetic test examples](docs/figures/priority_confusion_matrix.png)

High classification performance is expected in part because the target labels are generated from rules using features also available to the classifier. The duration predictions are generated before the priority split, so priority assessment is not a fully independent end-to-end evaluation. See [technical notes](docs/TECHNICAL_NOTES.md) and [raw evaluation](docs/evaluation.json).

## Getting started

Install Python 3.12, extract or clone this repository, then open a terminal in its root.

```bash
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

```bash
python -m pip install -r requirements.txt
python -m streamlit run Home.py
```

Streamlit opens the application locally. The bundled original trained models load automatically from the two archive parts plus the priority model: no retraining or Git LFS required. A fresh SQLite database is created on first launch. Only load model files you trust (joblib/pickle is not a safe format for untrusted files).

## Repository layout

```text
Home.py                    Dashboard and task interaction
pages/                     Mood tracker, fixed blocks, weekly planner
styles/                    Original vintage CSS theme
database.py                SQLite schema and operations
ml_predict.py              Feature extraction and inference
model_io.py                Original model loading
scheduler.py               Availability and slot scoring
task_splitting.py          Task decomposition
task_flow_manager.py       Workload, urgency and task flow
train_models.py            Original training logic
models/                    Losslessly packaged fitted artifacts
data/                      Dataset provenance and access instructions
docs/                      Evaluation, limitations, release notes
scripts/                   Reproducible evaluation and plotting
tests/                     Automated core and UI smoke checks
```

## Retraining and verification

Training inputs are intentionally not redistributed. Obtain the exact authorized sources as described in [data/README.md](data/README.md). Place them in the project root and run:

```bash
python train_models.py
python scripts/evaluate.py
python scripts/plot_confusion_matrix_priority.py
```

This creates fresh local model files and a synthetic table, which are ignored by Git. To reproduce the archived model results, use the exact original saved synthetic CSV from the private archive and the bundled original model pair, not a newly generated table.

Run tests with:

```bash
python -m unittest discover -s tests -v
```

## Limitations and future work

- Evaluate duration against real observed task times and compare against strong baseline strategies.
- Validate priority labels with human judgments and a separate end-to-end holdout.
- Improve scheduler preference handling and candidate coverage; mood scoring is a preference heuristic, not a hard restriction or mental-health intervention.
- Extend conflict, deadline and cross-platform export tests.
- Add authentication and isolated user storage before any shared online deployment.

## Credits and publication

Graduation project by Mimi (display name). Dataset credits and links are in [data/README.md](data/README.md). No open-source license has been assigned pending author/academic approval. This is a local academic prototype, not a clinical tool. Review dataset/model rights and any institutional or collaborator obligations before public release.
