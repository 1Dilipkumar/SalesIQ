# SalesIQ — AI-Powered Sales Intelligence Platform

SalesIQ is an interactive sales analytics application that transforms uploaded sales datasets into meaningful business insights through data cleaning, interactive dashboards, and natural-language AI analysis.

## Features

### 1. Data Cleaning & Profiling
- Upload CSV and Excel datasets.
- Clean and prepare sales data for analysis.
- Identify missing values, duplicates, and data-quality issues.
- Generate data profiling and cleaning reports.
- Export cleaned datasets and reports.

### 2. Interactive Sales Dashboard
- Revenue, order count, average order value, and units sold KPIs.
- Dynamic filters based on available dataset columns.
- Monthly revenue trends.
- Product, category, and regional performance analysis.
- Interactive charts and downloadable analytics.

### 3. AI Sales Analyst
- Ask business questions in natural language.
- Convert questions into SQL queries.
- Validate generated SQL before execution.
- Execute read-only queries against the uploaded dataset.
- Return business insights with supporting query results.

### 4. Dynamic Dataset Understanding Engine
- Inspect uploaded dataset schemas and column types.
- Identify business concepts through semantic column matching.
- Adapt analysis to different dataset structures.
- Generate SQL using the actual available columns.
- Validate queries against the dataset schema.

## Technology Stack

- **Language:** Python
- **Frontend:** Streamlit
- **Data Processing:** Pandas, NumPy
- **Database:** SQLite
- **Query Language:** SQL
- **Visualization:** Plotly
- **AI Integration:** Ollama / Groq API
- **LLM:** Qwen 2.5:3B locally; GPT-OSS 120B through Groq cloud

## Run Locally (Mac)

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd SalesIQ
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your local `.env` file:

```env
AI_PROVIDER=ollama
```

Make sure Ollama is installed and the `qwen2.5:3b` model is available.

Start the application:

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

## Cloud AI Configuration

SalesIQ can also use Groq-hosted AI for remote deployments.

Configure the following secrets in your deployment environment:

```toml
AI_PROVIDER = "cloud"
AI_MODEL = "openai/gpt-oss-120b"
OPENAI_BASE_URL = "https://api.groq.com/openai/v1"
OPENAI_API_KEY = "YOUR_GROQ_API_KEY"
```

Never commit API keys, `.env` files, or private datasets to GitHub.

## Project Structure

```text
SalesIQ/
├── app.py
├── modules/
│   ├── ai_analyst.py
│   ├── analytics.py
│   ├── data_cleaner.py
│   ├── data_generator.py
│   ├── data_loader.py
│   ├── data_profiler.py
│   └── ui.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Project Goals

SalesIQ demonstrates how data processing, business intelligence, SQL, and large language models can work together to make sales analytics more accessible.

**Status:** Active development — preparing for public deployment.