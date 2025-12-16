# Dockerfile

# ใช้ Base Image ที่มีขนาดเล็ก (Official Python Image)
FROM python:3.11-slim

# ตั้งค่า Environment Variables
# PYTHONDONTWRITEBYTECODE=1: ไม่ให้เขียนไฟล์ .pyc (ลดขยะใน Container)
# PYTHONUNBUFFERED=1: ให้ log ออกมาทันที (ไม่ต้องรอ buffer)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# กำหนด Working Directory
WORKDIR /app

# Install dependencies (Copy ไฟล์ requirements มาก่อน เพื่อใช้ประโยชน์จาก Docker Cache Layer)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade -r requirements.txt

# สร้าง User ใหม่ (Non-root user) เพื่อความปลอดภัย
# ถ้าไม่สร้าง Default จะเป็น root ซึ่งมีความเสี่ยงใน Production
RUN adduser --disabled-password --gecos "" appuser

# Copy Source Code ทั้งหมดเข้า Container
COPY . .

# เปลี่ยนเจ้าของไฟล์ทั้งหมดให้เป็น appuser
RUN chown -R appuser:appuser /app

# Switch ไปใช้ User ที่สร้างขึ้น
USER appuser

# Expose Port (เพื่อบอกว่า Container นี้ใช้ Port อะไร)
EXPOSE 8000

# Command เริ่มต้น (Production Mode)
# เราจะ Override command นี้ใน docker-compose สำหรับ Dev mode
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]