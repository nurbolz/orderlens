@echo off
cd /d "%~dp0"
set TELEGRAM_TOKEN=ваш_токен
set OWNER_ID=1838226550
start "Сайт" cmd /k python manage.py runserver
start "Бот" cmd /k python manage.py runbot