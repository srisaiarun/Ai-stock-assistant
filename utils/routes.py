import os
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_file,
    session,
)

from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from utils.analytics import compute_analytics
from utils.export_utils import (
    analytics_to_excel_bytes,
    analytics_to_pdf_bytes,
    analytics_to_csv,
    analytics_to_markdown,
)
from utils.llm import ask_llm
from utils.visualization import suggest_visualizations
from utils.query_planner import plan_query, execute_plan

ALLOWED_EXTENSION = "csv"
MAX_UPLOAD_SIZE = 32 * 1024 * 1024

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
        static_url_path="/static",
    )

    app.secret_key = os.getenv(
        "SECRET_KEY",
        "erp-ai-assistant-secret"
    )

    app.config["UPLOAD_FOLDER"] = str(BASE_DIR / "uploads")
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_SIZE

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    @app.route("/")
    def index() -> Any:
        history = session.get("chat_history", [])
        uploaded_filename = session.get("uploaded_filename", "")

        return render_template(
            "index.html",
            chat_history=history,
            uploaded_filename=uploaded_filename,
        )

    @app.route("/upload", methods=["POST"])
    def upload_csv() -> Any:
        if "file" not in request.files:
            return jsonify({"success": False, "error": "No file part was provided."}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"success": False, "error": "No file was selected."}), 400

        if not allowed_file(file.filename):
            return jsonify({"success": False, "error": "Please upload a valid CSV file."}), 400

        try:
            filename = secure_filename(file.filename)

            save_path = save_uploaded_file(
                file,
                filename,
                app.config["UPLOAD_FOLDER"],
            )

            df = pd.read_csv(save_path)

            if df.empty:
                return jsonify({"success": False, "error": "The uploaded CSV is empty."}), 400

            analytics = compute_analytics(df)
            schema = analytics.get("summary", {})
            visuals = suggest_visualizations(schema)

            session["uploaded_file"] = save_path
            session["uploaded_filename"] = os.path.basename(save_path)
            session["chat_history"] = []
            session.modified = True

            response = jsonify(
                {
                    "success": True,
                    "filename": os.path.basename(save_path),
                    "rows": int(len(df)),
                    "columns": int(len(df.columns)),
                    "column_names": list(df.columns),
                    "preview": analytics.get("summary", {}).get("sample_rows", []),
                    "schema": schema,
                    "analytics": analytics,
                    "visualizations": visuals,
                }
            )
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            return response

        except pd.errors.EmptyDataError:
            return jsonify({"success": False, "error": "The uploaded file contains no data."}), 400

        except pd.errors.ParserError:
            return jsonify({"success": False, "error": "The CSV file could not be parsed. Please check the format."}), 400

        except RequestEntityTooLarge:
            return jsonify({"success": False, "error": "The file is too large. Please upload a smaller CSV."}), 413

        except Exception as exc:
            return jsonify({"success": False, "error": f"Upload failed: {str(exc)}"}), 500

    @app.route("/api/filtered_analytics", methods=["POST"])
    def filtered_analytics() -> Any:
        """Return analytics for the uploaded dataset after applying provided filters.

        Expected JSON body: { filters: { column_name: { values: [...] } }, top_n: 10, sort: {...} }
        """
        payload = request.get_json(silent=True) or {}
        filters = payload.get("filters") or {}

        uploaded_path = get_uploaded_file_path(session)
        if not uploaded_path:
            return jsonify({"error": "Please upload a CSV file first."}), 400

        try:
            df = pd.read_csv(uploaded_path)
        except Exception as exc:
            return jsonify({"error": f"Unable to read uploaded CSV: {exc}"}), 500

        try:
            filtered = apply_filters(df, filters)
            import json

            analytics = compute_analytics(filtered)

# Check analytics
            try:
                json.dumps(analytics, allow_nan=False)
                print("✅ Analytics JSON is valid")
            except Exception as e:
                print("❌ Analytics contains invalid value:", e)
                raise

            visuals = suggest_visualizations(analytics.get("summary", {}))

# Check visualizations
            try:
                json.dumps(visuals, allow_nan=False)
                print("✅ Visualizations JSON is valid")
            except Exception as e:
                print("❌ Visualizations contain invalid value:", e)
                raise

            response = jsonify({
                "success": True,
                "filters": filters,
                "rows": int(len(filtered)),
                "columns": int(len(filtered.columns)),
                "analytics": analytics,
                "visualizations": visuals,
      })
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            return response

        except Exception as exc:
            return jsonify({"error": f"Failed to compute filtered analytics: {exc}"}), 500

        except pd.errors.EmptyDataError:
            return jsonify({"success": False, "error": "The uploaded file contains no data."}), 400

        except pd.errors.ParserError:
            return jsonify({"success": False, "error": "The CSV file could not be parsed. Please check the format."}), 400

        except RequestEntityTooLarge:
            return jsonify({"success": False, "error": "The file is too large. Please upload a smaller CSV."}), 413

        except Exception as exc:
            return jsonify({"success": False, "error": f"Upload failed: {str(exc)}"}), 500

    @app.route("/chat", methods=["POST"])
    def chat() -> Any:
        payload = request.get_json(silent=True) or {}
        question = (payload.get("message") or "").strip()
        filters = payload.get("filters") or {}

        if not question:
            return jsonify({"error": "Please enter a question."}), 400

        uploaded_path = get_uploaded_file_path(session)

        if not uploaded_path:
            return jsonify({"error": "Please upload a CSV file before chatting."}), 400

        try:
            df = pd.read_csv(uploaded_path)

        except Exception as exc:
            return jsonify({"error": f"Unable to read uploaded CSV: {str(exc)}"}), 500

        try:
            # If filters are provided, apply them before computing analytics and planning
            if filters:
                df = apply_filters(df, filters)

            analytics = compute_analytics(df)

            # Plan and execute the query deterministically on the filtered dataframe
            plan = plan_query(question, df)
            query_result = execute_plan(plan, df)

            # Prepare minimal payload for the LLM: only structured analytics and query result (filtered)
            llm_payload = {
                "schema": analytics.get("summary", {}),
                "analytics": analytics,
                "query_result": query_result,
            }

            answer = ask_llm(llm_payload, question)

            history = session.get("chat_history", [])
            history.append({"role": "user", "content": question})
            history.append({"role": "assistant", "content": answer})
            session["chat_history"] = history

            response = jsonify({"answer": answer, "query_result": query_result})
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            return response

        except Exception as exc:
            return jsonify({"error": f"LLM is unavailable or the selected model is missing. Details: {exc}"}), 503

    @app.route("/export/excel")
    def export_excel() -> Any:
        uploaded_path = get_uploaded_file_path(session)

        if not uploaded_path:
            return jsonify(
                {
                    "error": "Upload a CSV file before requesting exports."
                }
            ), 400

        try:
            df = pd.read_csv(uploaded_path)
            analytics = compute_analytics(df)

            excel_bytes = analytics_to_excel_bytes(analytics)

            return send_file(
                BytesIO(excel_bytes),
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                as_attachment=True,
                download_name="dataset_analytics.xlsx",
            )

        except Exception as exc:
            return jsonify(
                {
                    "error": f"Export failed: {exc}"
                }
            ), 500

    @app.route("/export/pdf")
    def export_pdf() -> Any:
        uploaded_path = get_uploaded_file_path(session)

        if not uploaded_path:
            return jsonify(
                {
                    "error": "Upload a CSV file before requesting exports."
                }
            ), 400

        try:
            df = pd.read_csv(uploaded_path)
            analytics = compute_analytics(df)

            pdf_bytes = analytics_to_pdf_bytes(analytics)

            return send_file(
                BytesIO(pdf_bytes),
                mimetype="application/pdf",
                as_attachment=True,
                download_name="dataset_analytics.pdf",
            )

        except Exception as exc:
            return jsonify(
                {
                    "error": f"Export failed: {exc}"
                }
            ), 500

    @app.route("/export/csv")
    def export_csv() -> Any:
        uploaded_path = get_uploaded_file_path(session)

        if not uploaded_path:
            return jsonify(
                {
                    "error": "Upload a CSV file before requesting exports."
                }
            ), 400

        try:
            df = pd.read_csv(uploaded_path)
            analytics = compute_analytics(df)
            csv_bytes = analytics_to_csv(analytics)

            return send_file(
                BytesIO(csv_bytes),
                mimetype="text/csv",
                as_attachment=True,
                download_name="dataset_analytics.csv",
            )

        except Exception as exc:
            return jsonify(
                {
                    "error": f"Export failed: {exc}"
                }
            ), 500

    @app.route("/export/markdown")
    def export_markdown() -> Any:
        uploaded_path = get_uploaded_file_path(session)

        if not uploaded_path:
            return jsonify(
                {
                    "error": "Upload a CSV file before requesting exports."
                }
            ), 400

        try:
            df = pd.read_csv(uploaded_path)
            analytics = compute_analytics(df)
            markdown_text = analytics_to_markdown(analytics)
            return send_file(
                BytesIO(markdown_text.encode("utf-8")),
                mimetype="text/markdown",
                as_attachment=True,
                download_name="dataset_analytics.md",
            )

        except Exception as exc:
            return jsonify(
                {
                    "error": f"Export failed: {exc}"
                }
            ), 500

    @app.route("/health")
    def health() -> Any:
        return jsonify(
            {
                "status": "ok",
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        )

    return app
def apply_filters(df: pd.DataFrame, filters: Dict[str, Any]) -> pd.DataFrame:
    """Apply simple filters to a dataframe.

    filters: {column_name: {"values": [...]} }
    Currently supports categorical inclusion filters. Returns a filtered copy.
    """
    if not filters:
        return df

    result = df
    try:
        for col, spec in filters.items():
            vals = spec.get("values") if isinstance(spec, dict) else spec
            if vals is None:
                continue
            # Support single value or list
            if not isinstance(vals, (list, tuple, set)):
                vals = [vals]
            # Apply filter safely: skip missing columns
            if col in result.columns:
                result = result[result[col].isin(vals)]
        return result

    except Exception:
        return df
def allowed_file(filename: str) -> bool:
    """
    Returns True only for CSV files.
    """
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() == ALLOWED_EXTENSION
    )


def save_uploaded_file(file, filename: str, upload_folder: str) -> str:
    """
    Saves the uploaded file.
    If the filename already exists,
    append _1, _2, ... to avoid overwriting.
    """

    save_path = os.path.join(upload_folder, filename)

    counter = 1

    while os.path.exists(save_path):
        base_name, extension = os.path.splitext(filename)
        save_path = os.path.join(
            upload_folder,
            f"{base_name}_{counter}{extension}",
        )
        counter += 1

    file.save(save_path)

    return save_path


def get_uploaded_file_path(session_data: Dict[str, Any]) -> str | None:
    """
    Returns the uploaded CSV path from session.
    """

    uploaded_path = session_data.get("uploaded_file")

    if uploaded_path and os.path.exists(uploaded_path):
        return uploaded_path

    return None