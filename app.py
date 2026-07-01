import os
from utils.routes import create_app

print("Groq Key:", os.getenv("GROQ_API_KEY"))

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)