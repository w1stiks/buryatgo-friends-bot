# Railway / Render deploy
# 1. Create new project on railway.app
# 2. Connect GitHub or upload this folder
# 3. Set environment variable BOT_TOKEN
# 4. Start command: python main.py

FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "main.py"]
