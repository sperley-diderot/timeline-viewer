# Timeline Viewer

A Streamlit app for viewing and debugging timeline orchestrator output from Redis cache.

## Setup

```bash
git clone https://github.com/sperley-diderot/timeline-viewer.git
cd timeline-viewer
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

## Configuration

Set the `REDIS_DSN` environment variable to connect to a different Redis instance:

```bash
REDIS_DSN=redis://your-redis-host:6379 streamlit run app.py
```

Default: `redis://svc.grvxr.com`

## Features

- Fetch and display timeline data from Redis by key
- View events grouped by date with timeline badges
- Show/hide duplicate events (filtered by the duplicate filter)
- Search events by UUID
- View detailed event metadata (timestamps, domain reliability, article UUIDs)
- Duplicates shown in red with similarity score and original event reference
- Raw JSON view for debugging
