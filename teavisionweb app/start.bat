@echo off
echo ============================================
echo   Tea Analysis System - TeaVision Web App
echo   Project 25-26J-133
echo ============================================
echo.
echo Starting Smart Auction Backend (FastAPI) on port 8001...
start "Smart Auction Backend" cmd /k "cd /d C:\Nipuna\TEST\teavisionweb app\smart_auction_backend && python run.py"
echo Waiting for Smart Auction models to load...
timeout /t 5 /nobreak > nul
echo.
echo Starting Main Backend (FastAPI) on port 8000...
start "Tea Backend" cmd /k "cd /d C:\Nipuna\TEST\teavisionweb app\backend && python main.py"
echo Waiting for backend to initialize...
timeout /t 5 /nobreak > nul
echo.
echo Starting Frontend (React) on port 3000...
start "Tea Frontend" cmd /k "cd /d C:\Nipuna\TEST\teavisionweb app\frontend && npm run dev"
echo Waiting for frontend to initialize...
timeout /t 5 /nobreak > nul
echo.
echo ============================================
echo   All services are running!
echo   - Smart Auction Backend: http://127.0.0.1:8001
echo   - Main Backend:          http://127.0.0.1:8000
echo   - Frontend:              http://localhost:3000
echo ============================================
start http://localhost:3000
