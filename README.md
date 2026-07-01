# ERP AI Assistant

ERP AI Assistant is a polished Flask-based web app that lets teams upload ERP or supply chain CSV files, inspect the dataset, and ask natural-language questions to a locally running Ollama model.

## Features

- Modern landing page with hero, feature cards, and a dashboard-style interface
- CSV upload with preview, row/column stats, and column names
- AI chat experience for inventory, supplier, and forecasting questions
- Automatic business insights after upload
- Responsive dark UI with animations and toast notifications
- Graceful error handling for invalid files, missing uploads, and Ollama issues

## Tech Stack

- Python 3.11+
- Flask
- Pandas
- Ollama
- Bootstrap 5
- Vanilla JavaScript

## Installation

1. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
.venv\Scripts\activate  # Windows
```

2. Install Python dependencies

```bash
pip install -r requirements.txt
```

3. Install Ollama and pull the default model

```bash
ollama pull gemma3:1b
```

If you prefer another model, set the environment variable:

```bash
set OLLAMA_MODEL=llama3.2:1b
```

## Run the app

### Windows

```bat
run.bat
```

### macOS/Linux

```bash
python app.py
```

If the default Python command does not work on Windows, use the installed Python 3.11 runtime directly:

```bat
"%LOCALAPPDATA%\Programs\Python\Python311\python.exe" app.py
```

Open your browser at:

```text
http://127.0.0.1:5000/
```

## Example Questions

- Which items are low in stock?
- Summarize this inventory.
- Which supplier has the maximum products?
- What is the average stock?
- Show expensive products.
- Recommend reorder quantities.
- What trends do you notice?

## Example Screenshots

- Upload panel with CSV selection and drag-and-drop styling
- Dashboard preview showing row, column, and sample data details
- Chat panel with AI-generated business insights and conversation history

## Future Improvements

- Add authentication and multi-user workspaces
- Support Excel and database-backed uploads
- Add charts for inventory trends and reorder recommendations
- Integrate with ERP APIs such as SAP or NetSuite
