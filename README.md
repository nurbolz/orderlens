# OrderLens MVP (сайт + Telegram-бот)
    pip install -r requirements.txt
    python manage.py makemigrations shop
    python manage.py migrate
    python manage.py runserver        # терминал 1: сайт

Бот (терминал 2, в той же папке). Windows (cmd):

    set TELEGRAM_TOKEN=ваш_токен
    set OWNER_ID=ваш_id
    python manage.py runbot

macOS/Linux: вместо set используйте export TELEGRAM_TOKEN=... и export OWNER_ID=...
Токен нельзя хранить в коде и выкладывать на GitHub.
