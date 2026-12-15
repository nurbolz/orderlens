@echo off
cd /d "%~dp0"
set TELEGRAM_TOKEN=9126357223:AAFCDYkuMAYabxDvXUrNVsg8XWMnNoFuqMU
set OWNER_ID=1838226550
start "Сайт" cmd /k venv\Scripts\python manage.py runserver
start "Бот" cmd /k venv\Scripts\python manage.py runbot