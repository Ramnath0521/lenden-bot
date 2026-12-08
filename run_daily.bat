@echo off
cd /d C:\Users\Ramnath\lenden-bot
echo ===== %date% %time% ===== >> output\run.log
.venv\Scripts\python -m lenden_bot.main >> output\run.log 2>&1
set RC=%errorlevel%
echo exit code %RC% >> output\run.log
exit /b %RC%
