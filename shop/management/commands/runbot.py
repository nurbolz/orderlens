import os
from datetime import timedelta
from decimal import Decimal, InvalidOperation
import telebot
from telebot import types
from django.core.management.base import BaseCommand
from django.utils import timezone
from shop.models import Product, Sale, Expense, COUNTED
from shop.views import totals

STATUS_TEXT = {"confirmed": "подтверждён", "canceled": "отменён"}

class Command(BaseCommand):
    help = "Запуск Telegram-бота магазина"

    def handle(self, *args, **options):
        token, owner = os.getenv("TELEGRAM_TOKEN"), os.getenv("OWNER_ID")
        if not token or not owner:
            raise SystemExit("Задайте переменные TELEGRAM_TOKEN и OWNER_ID (см. README.md)")
        owner = int(owner)
        bot = telebot.TeleBot(token, threaded=False)
        Btn = types.InlineKeyboardButton

        @bot.message_handler(commands=["start"])
        def start(m):
            kb = types.InlineKeyboardMarkup()
            for p in Product.objects.order_by("name"):
                kb.add(Btn(f"{p.name} — {p.price:g} сом", callback_data=f"p:{p.id}"))
            bot.send_message(m.chat.id, "Выберите товар:" if kb.keyboard else "Каталог пока пуст.", reply_markup=kb)

        @bot.callback_query_handler(func=lambda c: c.data.startswith("p:"))
        def pick(c):
            pid = int(c.data[2:])
            kb = types.InlineKeyboardMarkup(row_width=5)
            kb.add(*[Btn(str(n), callback_data=f"q:{pid}:{n}") for n in range(1, 6)])
            bot.answer_callback_query(c.id)
            bot.send_message(c.message.chat.id, "Сколько штук?", reply_markup=kb)

        @bot.callback_query_handler(func=lambda c: c.data.startswith("q:"))
        def qty(c):
            _, pid, n = c.data.split(":")
            bot.answer_callback_query(c.id)
            msg = bot.send_message(c.message.chat.id, "Как вас зовут?")
            bot.register_next_step_handler(msg, ask_phone, int(pid), int(n))

        def ask_phone(m, pid, n):
            if not m.text:
                return start(m)
            kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
            kb.add(types.KeyboardButton("Поделиться номером", request_contact=True))
            msg = bot.send_message(m.chat.id, "Нажмите кнопку или напишите номер телефона:", reply_markup=kb)
            bot.register_next_step_handler(msg, finish, pid, n, m.text.strip()[:100])

        def finish(m, pid, n, name):
            phone = m.contact.phone_number if m.contact else (m.text or "").strip()[:30]
            p = Product.objects.filter(id=pid).first()
            gone = types.ReplyKeyboardRemove()
            if not p or not phone:
                return bot.send_message(m.chat.id, "Не получилось. Начните заново: /start", reply_markup=gone)
            s = Sale.objects.create(product=p, quantity=n, price=p.price, cost=p.cost, status="new",
                                    customer_name=name, phone=phone, source="telegram", chat_id=m.chat.id)
            bot.send_message(m.chat.id, f"Заказ №{s.id} принят: {p.name} × {n} = {s.total:g} сом. Мы свяжемся с вами.", reply_markup=gone)
            kb = types.InlineKeyboardMarkup()
            kb.add(Btn("Подтвердить", callback_data=f"ok:{s.id}"), Btn("Отменить", callback_data=f"no:{s.id}"))
            bot.send_message(owner, f"Новый заказ №{s.id}\n{p.name} × {n} = {s.total:g} сом\n{name}, {phone}", reply_markup=kb)

        @bot.callback_query_handler(func=lambda c: c.data[:3] in ("ok:", "no:"))
        def decide(c):
            if c.from_user.id != owner:
                return bot.answer_callback_query(c.id, "Нет доступа")
            s = Sale.objects.filter(id=int(c.data[3:]), status="new").first()
            if not s:
                return bot.answer_callback_query(c.id, "Заказ уже обработан")
            s.status = "confirmed" if c.data[:2] == "ok" else "canceled"
            s.save()
            bot.answer_callback_query(c.id, "Готово")
            bot.edit_message_text(f"Заказ №{s.id}: {STATUS_TEXT[s.status]}", c.message.chat.id, c.message.message_id)
            if s.chat_id:
                bot.send_message(s.chat_id, f"Ваш заказ №{s.id} {STATUS_TEXT[s.status]}.")

        @bot.message_handler(commands=["profit"])
        def profit(m):
            if m.from_user.id != owner:
                return
            d = timezone.localdate() - timedelta(days=6)
            t = totals(Sale.objects.filter(status__in=COUNTED, date__gte=d), Expense.objects.filter(date__gte=d))
            bot.send_message(m.chat.id, f"За 7 дней: выручка {t['revenue']:g}, расходы {t['cogs'] + t['extra']:g}, чистая прибыль {t['profit']:g} сом.")

        @bot.message_handler(commands=["expense"])
        def expense(m):
            if m.from_user.id != owner:
                return
            parts = m.text.split()[1:]
            try:
                amount = Decimal(parts[1].replace(",", "."))
                assert amount > 0
            except (IndexError, InvalidOperation, AssertionError):
                return bot.send_message(m.chat.id, "Формат: /expense реклама 1500\nКатегории: реклама, доставка, упаковка, прочее")
            cat = next((c for c, _ in Expense.CATEGORIES if c.lower() == parts[0].lower()), "Прочее")
            Expense.objects.create(category=cat, amount=amount)
            bot.send_message(m.chat.id, f"Расход записан: {cat}, {amount:g} сом.")

        C = types.BotCommand
        guest = [C("start", "Открыть каталог")]
        bot.set_my_commands(guest)
        try:  # расширенное меню только в чате владельца
            bot.set_my_commands(guest + [C("profit", "Прибыль за 7 дней"), C("expense", "Записать расход")],
                                scope=types.BotCommandScopeChat(owner))
        except Exception:
            self.stdout.write("Меню владельца не задано: сначала отправьте боту /start со своего аккаунта и перезапустите бота.")
        self.stdout.write("Бот запущен. Остановить: Ctrl+C")
        bot.infinity_polling()