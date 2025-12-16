# frontend/Dockerfile
FROM python:3.11-slim

# ตั้งค่า Environment ไม่ให้เก็บ cache และ log ทันที
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# สร้าง User เพื่อความปลอดภัย (Optional แต่แนะนำสำหรับ Sr. Level)
RUN adduser --disabled-password --gecos "" appuser
COPY . .
RUN chown -R appuser:appuser /app
USER appuser

# Expose Port ของ Streamlit
EXPOSE 8501

# Healthcheck (เช็คว่าหน้าเว็บขึ้นหรือยัง)
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# คำสั่งรัน (รวม flag ปิดการเก็บ stat ของ streamlit)
CMD ["streamlit", "run", "main.py", "--server.port=8501", "--server.address=0.0.0.0", "--browser.gatherUsageStats=false"]