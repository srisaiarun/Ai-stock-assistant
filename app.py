import os
from datetime import datetime

import pandas as pd
from flask import Flask, jsonify, render_template, request, session
from ollama import Client
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "erp-ai-assistant-secret")
app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(__file__), "uploads")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

ALLOWED_EXTENSION = "csv"
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:1b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() == ALLOWED_EXTENSION


def get_uploaded_file_path() -> str | None:
    uploaded_path = session.get("uploaded_file")
    if uploaded_path and os.path.exists(uploaded_path):
        return uploaded_path
    return None


def calculate_business_insights(df: pd.DataFrame) -> dict:
    insights = []
    if df.empty:
        return {
            "summary": ["No rows available for analysis."],
            "metrics": {
                "total_products": 0,
                "average_stock": 0,
                "highest_stock": 0,
                "lowest_stock": 0,
                "missing_values": 0,
                "potential_risks": ["No data available for risk analysis."],
            },
        }

    total_products = len(df)
    insights.append(f"Total products: {total_products}")

    stock_column = next(
        (
            column
            for column in df.columns
            if "stock" in column.lower() or "quantity" in column.lower() or "qty" in column.lower()
        ),
        None,
    )

    if stock_column and pd.api.types.is_numeric_dtype(df[stock_column]):
        stock_series = pd.to_numeric(df[stock_column], errors="coerce")
        average_stock = round(float(stock_series.mean()), 2)
        highest_stock = round(float(stock_series.max()), 2)
        lowest_stock = round(float(stock_series.min()), 2)
        low_stock_items = int((stock_series < max(1, average_stock * 0.25)).sum())
        insights.extend(
            [
                f"Average stock: {average_stock}",
                f"Highest stock: {highest_stock}",
                f"Lowest stock: {lowest_stock}",
            ]
        )
        if low_stock_items:
            insights.append(f"Potential low stock alerts: {low_stock_items} records")
        else:
            insights.append("No obvious low stock alerts detected.")
    else:
        insights.append("No stock-like column detected for stock analysis.")

    missing_values = int(df.isna().sum().sum())
    insights.append(f"Missing values: {missing_values}")

    if missing_values:
        insights.append("Missing values may affect forecasting accuracy.")

    supplier_column = next((column for column in df.columns if "supplier" in column.lower()), None)
    if supplier_column:
        supplier_counts = df[supplier_column].dropna().value_counts().head(3)
        if not supplier_counts.empty:
            top_supplier = supplier_counts.index[0]
            insights.append(f"Top supplier: {top_supplier}")

    risks = []
    if stock_column and pd.api.types.is_numeric_dtype(df[stock_column]):
        low_stock_threshold = max(1, round(float(stock_series.mean()) * 0.25, 2))
        risky_items = df.loc[stock_series < low_stock_threshold]
        if not risky_items.empty:
            risks.append(f"{len(risky_items)} items are near or below the low-stock threshold.")
    if missing_values:
        risks.append("Missing values may require cleanup before planning.")
    if not risks:
        risks.append("No immediate supply risks detected from the current view.")

    return {
        "summary": insights,
        "metrics": {
            "total_products": total_products,
            "average_stock": average_stock if stock_column else 0,
            "highest_stock": highest_stock if stock_column else 0,
            "lowest_stock": lowest_stock if stock_column else 0,
            "missing_values": missing_values,
            "potential_risks": risks,
        },
    }


def build_prompt(df: pd.DataFrame, question: str) -> str:
    return (
        "You are an ERP and Supply Chain AI assistant.\n\n"
        "Analyze the following CSV data.\n\n"
        "Answer professionally.\n\n"
        "If insufficient information exists, clearly mention it.\n\n"
        "Provide concise business insights.\n\n"
        f"{df.to_markdown(index=False)}\n\n"
        f"User question: {question}"
    )


def get_llm_answer(prompt: str) -> str:
    client = Client(host=OLLAMA_HOST)

    response = client.chat(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    if hasattr(response, "message"):
        return response.message.content.strip()

    if isinstance(response, dict):
        return response["message"]["content"].strip()

    return str(response)


@app.route("/")
def index():
    history = session.get("chat_history", [])
    uploaded_filename = session.get("uploaded_filename", "")
    return render_template(
        "index.html",
        chat_history=history,
        uploaded_filename=uploaded_filename,
    )


@app.route("/upload", methods=["POST"])
def upload_csv():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file part was provided."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"success": False, "error": "No file was selected."}), 400

    if not allowed_file(file.filename):
        return jsonify({"success": False, "error": "Please upload a valid CSV file."}), 400

    try:
        filename = secure_filename(file.filename)
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        counter = 1
        while os.path.exists(save_path):
            base_name, extension = os.path.splitext(filename)
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], f"{base_name}_{counter}{extension}")
            counter += 1

        file.save(save_path)
        df = pd.read_csv(save_path)

        if df.empty:
            return jsonify({"success": False, "error": "The uploaded CSV is empty."}), 400

        preview = df.head(5).to_dict(orient="records")
        insights = calculate_business_insights(df)

        session["uploaded_file"] = save_path
        session["uploaded_filename"] = os.path.basename(save_path)
        session["chat_history"] = []

        return jsonify(
            {
                "success": True,
                "filename": os.path.basename(save_path),
                "rows": int(len(df)),
                "columns": int(len(df.columns)),
                "column_names": list(df.columns),
                "preview": preview,
                "insights": insights,
            }
        )
    except pd.errors.EmptyDataError:
        return jsonify({"success": False, "error": "The uploaded file contains no data."}), 400
    except pd.errors.ParserError:
        return jsonify({"success": False, "error": "The CSV file could not be parsed. Please check the format."}), 400
    except RequestEntityTooLarge:
        return jsonify({"success": False, "error": "The file is too large. Please upload a smaller CSV."}), 413
    except Exception as exc:
        return jsonify({"success": False, "error": f"Upload failed: {str(exc)}"}), 500


@app.route("/chat", methods=["POST"])
def chat():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("message") or "").strip()

    if not question:
        return jsonify({"error": "Please enter a question."}), 400

    uploaded_path = get_uploaded_file_path()
    if not uploaded_path:
        return jsonify({"error": "Please upload a CSV file before chatting."}), 400

    try:
        df = pd.read_csv(uploaded_path)
    except Exception as exc:
        return jsonify({"error": f"Unable to read uploaded CSV: {str(exc)}"}), 500

    prompt = build_prompt(df, question)

    try:
        answer = get_llm_answer(prompt)
    except Exception as exc:
        return jsonify({"error": f"Ollama is unavailable or the selected model is missing. Details: {exc}"}), 503

    history = session.get("chat_history", [])
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": answer})
    session["chat_history"] = history

    return jsonify({"answer": answer})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat() + "Z"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
