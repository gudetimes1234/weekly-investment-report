# ICONIQ Startup Intelligence Platform

A comprehensive startup tracking and analysis platform for ICONIQ Capital that scrapes the web for Series A/B startups (ARR > $10M), uses LLM-powered analysis for scoring, and generates weekly investment reports.

## Features

- **Multi-source Scraping**: TechCrunch, HackerNews, ProductHunt, Y Combinator, VentureBeat, SEC EDGAR, Crunchbase
- **LLM-Powered Analysis**: Uses Ollama with Llama 3.1 8B for company analysis and scoring
- **Semantic Search**: Hybrid text + vector search using pg_vector and sentence-transformers
- **Automated Scoring**: Combines heuristic factors with LLM insights for investment scoring
- **Weekly Reports**: Automated generation of investment intelligence reports
- **Real-time Alerts**: Slack notifications for high-priority startups and funding news
- **Modern Dashboard**: NiceGUI-based web interface

## Tech Stack

- **Backend**: Python 3.11, FastAPI
- **Frontend**: NiceGUI
- **Database**: Supabase (PostgreSQL with pg_vector, full-text search, pg_cron, pg_net)
- **LLM**: Ollama running Llama 3.1 8B locally
- **Embeddings**: sentence-transformers (all-MiniLM-L6-v2)
- **Scraping**: httpx (async) + BeautifulSoup4

## Project Structure

```
/startup-intel
├── scrapers/               # Web scrapers for various sources
│   ├── base.py            # AsyncBaseScraper class
│   ├── techcrunch.py
│   ├── hackernews.py
│   ├── producthunt.py
│   ├── yc_companies.py
│   ├── venturebeat.py
│   ├── sec_edgar.py
│   └── crunchbase.py
├── llm/                    # LLM components
│   ├── client.py          # Ollama client wrapper
│   ├── prompts.py         # Prompt templates
│   ├── embeddings.py      # sentence-transformers
│   └── analyzer.py        # Analysis orchestration
├── utils/                  # Utility modules
│   ├── dedup.py           # Fuzzy company matching
│   └── enrichment.py      # Data enrichment
├── ui/                     # NiceGUI dashboard
│   ├── dashboard.py
│   ├── company_detail.py
│   ├── weekly_report.py
│   ├── admin.py
│   ├── search.py
│   └── components.py
├── supabase/
│   ├── migrations/        # SQL migrations
│   └── functions/         # Edge functions (Deno)
├── main.py                # Application entry point
├── db.py                  # Supabase client
├── config.py              # Configuration
└── requirements.txt
```

## Setup

### 1. Prerequisites

- Python 3.11+
- Ollama installed and running
- Supabase project

### 2. Install Ollama and Pull Model

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull the model
ollama pull llama3.1:8b

# Test it works
ollama run llama3.1:8b "Hello"
```

### 3. Set Up Supabase

1. Create a new Supabase project
2. Run the migration scripts in order:
   - `supabase/migrations/001_initial_schema.sql`
   - `supabase/migrations/002_functions.sql`
   - `supabase/migrations/003_triggers.sql`
   - `supabase/migrations/004_cron_jobs.sql`
3. Enable required extensions (vector, pg_cron, pg_net)
4. Configure secrets (Slack webhook URL)

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Environment

```bash
cp .env.example .env
# Edit .env with your credentials
```

Required environment variables:
- `SUPABASE_URL`: Your Supabase project URL
- `SUPABASE_KEY`: Your Supabase anon/public key
- `SUPABASE_SERVICE_ROLE_KEY`: Your Supabase service role key (for admin operations)
- `OLLAMA_HOST`: Ollama server URL (default: http://localhost:11434)
- `SLACK_WEBHOOK_URL`: Slack webhook for notifications (optional)

### 6. Run the Application

```bash
python main.py
```

The application will start at `http://localhost:8000`

## API Endpoints

### Companies

- `GET /api/companies` - Get top companies
- `GET /api/companies/{id}` - Get company details
- `GET /api/search?q=query` - Search companies
- `GET /api/similar/{id}` - Get similar companies

### Scrapers

- `POST /api/scrape/{source}` - Run specific scraper
- `POST /api/scrape` - Run all scrapers

### Analysis

- `POST /api/analyze/{company_id}` - Analyze single company
- `POST /api/analyze/batch` - Batch analyze companies

### Reports

- `GET /api/reports/latest` - Get latest weekly report
- `GET /api/reports` - Get all reports

### System

- `GET /api/health` - Health check
- `GET /api/stats` - Dashboard statistics
- `GET /api/scrape-logs` - Scraper logs

## Scheduled Jobs

The following jobs run automatically via pg_cron:

- **Daily at 4 AM UTC**: Recalculate all company scores
- **Monday at 6 AM UTC**: Generate weekly report
- **Daily at 5 AM UTC**: Clean up old raw scrapes (keep 7 days)
- **Hourly**: Update ICONIQ similarity scores for new companies

## Investment Scoring

Companies are scored using a combination of:

### Heuristic Factors (60%)
- ARR Score (25 points max)
- Funding Recency (10 points max)
- Data Quality (5 points max)
- News Momentum (10 points max)
- ICONIQ Fit (10 points max)

### LLM Factors (40%)
- Market Opportunity (25%)
- Team Quality (25%)
- Product Differentiation (20%)
- Traction Signals (20%)
- ICONIQ Fit (10%)
- Risk Level (-10%)

A trend multiplier (1.0-1.5x) is applied based on score trajectory.

## License

Proprietary - ICONIQ Capital
