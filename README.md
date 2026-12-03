# 这是一个在线教学平台直播系统，可以共享白板、屏幕。

执行 sql/init.sql 建库；backend/.env.example 复制为 .env，改 MySQL 密码和 JWT\_SECRET。

后端：cd backend \&\& pip install -r requirements.txt \&\& python -m uvicorn app.main:app --reload --port 8000（或双击 start-backend.bat）。

前端：cd frontend \&\& npm install \&\& npm run dev（或双击 start-frontend.bat），访问 http://localhost:5173。前端 dist/ 已构建，后端也会直接托管。

