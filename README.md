# StudyMate AI

A personal AI-assisted study planner for students. Create your own syllabus, generate time-budgeted schedules, log study sessions and quiz scores, and receive explainable topic recommendations.

## Features

- **Overview:** seven-day study activity, quiz average and suggested focus.
- **My topics:** add, edit and remove subjects, topics, difficulty and exam dates.
- **Study planner:** select dates, weekdays, topics and daily availability; save a schedule, mark sessions complete and export CSV.
- **Progress:** record study minutes and optional quiz results, view trends, remove incorrect records and export CSV.
- **Recommendations:** rank topics by knowledge gaps, exam urgency, difficulty and review recency.
- **Adaptive ML:** a real scikit-learn Ridge regression model trained on local historical quiz examples once enough data is recorded.
- **SQLite persistence:** all records remain on the local device across restarts. No API key, paid service or external dataset needed.

## Run on Windows (PowerShell)

Install Python 3.10–3.12 (3.12 recommended). Extract the ZIP, open its StudyMate-AI folder in VS Code, then open the terminal:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501 if it does not open automatically. Using the virtual environment's Python directly avoids PowerShell activation-policy issues.

## macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

## First use

1. Open **My topics**, enter a subject such as Mathematics and a topic such as Fractions. Set difficulty and an optional exam date.
2. Add a few more topics (e.g., Biology / Cells, English / Grammar).
3. Open **Study planner**, choose your available days and study minutes, then generate the schedule.
4. After a session, mark it complete and optionally enter your actual quiz score.
5. Use **Progress** to log additional study sessions or assessments.
6. Open **Recommendations** to explore topic priorities. No fabricated quiz data is included.

## Architecture

```mermaid
flowchart TD
    A[Streamlit UI] --> B[SQLite storage]
    B --> C[Study and quiz history]
    C --> D[Mastery estimator]
    D --> E[Priority engine]
    E --> F[Time-budget scheduler]
    F --> B
    E --> A
```

## How the machine learning works

Each scored entry after prior history for the same topic becomes one training example. The feature vector uses only previous observations: recent score average, recent study time, days since prior study and assessment count. The target is the subsequent quiz score (0–100).

When there are at least eight sequential scored examples and varying targets, a standardized Ridge regression model is trained on the accumulated history. The app blends its prediction (35%) with the student's recent quiz average (65%). Before sufficient history, it uses a recent average or a neutral 50% planning assumption, explicitly identified as unassessed. There is no cloud AI service.

Topic priority = 48% knowledge gap + 25% approaching exam + 17% difficulty + 10% review recency. A session allocator uses priority and spreading penalties to distribute work within each selected day's budget. Sessions are up to 45 minutes in most cases; a final short remainder may be combined into a session. Regenerating replaces pending sessions in that date range and preserves completed sessions, including their allocated time. The algorithm is heuristic, not a guarantee of an optimal or educationally validated learning plan.

The model is an educational prototype, not a validated measure of student mastery. It is trained on the user's limited history and has no externally measured accuracy. Do not present estimates as official grades.

## Project layout

```
StudyMate-AI/
  app.py                     Streamlit interface
  planner.py                 ML, priorities and schedule
  storage.py                 SQLite persistence
  requirements.txt           Python dependencies
  tests/                     Core and UI smoke tests
  .streamlit/config.toml     Interface theme
  .github/workflows/ci.yml   Automated checks
  .gitignore
  README.md
```

Database is created automatically at `data/studymate.db`. Back it up while the app is stopped if required. It is excluded from Git. Set the environment variable STUDYMATE_DB to use an alternate local database file. This is a single-user local application, without authentication or secure multi-user isolation. Do not expose it publicly with real student data. Streamlit Community Cloud may discard local database changes on restart; use a hosted persistent database and authentication for production deployment.

## Tests

```bash
python -m unittest discover -s tests -v
```

CI runs the tests on Python 3.12 for pushes and pull requests.

## Publish to GitHub

Create an empty repository named `StudyMate-AI` under your own account. Inside the extracted project folder:

```bash
git init
git add .
git commit -m "Build adaptive AI study planner"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/StudyMate-AI.git
git push -u origin main
```

Replace YOUR_USERNAME with your GitHub username. Do not commit your local database or personal student information.

## Possible improvements

Individual user accounts, cloud persistence, calendar notifications, validated mastery models and accessible mobile-first enhancements.
