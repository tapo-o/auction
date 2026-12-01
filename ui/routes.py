"""Маршруты Flask: каждому окну интерфейса соответствуют маршрут и шаблон страницы, а методы окон – обработчики
кнопок и форм. Окна берутся по связям, начиная с LoginWindow, которое вернул Builder.build()."""
import os
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, g, jsonify, redirect, render_template, request, send_from_directory,
                   session)

from domain.auction_status import AuctionStatus
from domain.role import Role
from ui.access_denied import AccessDenied

LABELS: dict = {   # русские подписи значений перечислений и форматов торгов
    "seller": "продавец", "buyer": "покупатель", "moderator": "модератор",
    "on_moderation": "на модерации", "published": "опубликован", "rejected": "отклонён", "withdrawn": "снят",
    "sold": "продан", "open": "открыт", "finished": "завершён", "failed": "не состоялся",
    "pending": "ожидает", "paid": "оплачена", "cancelled": "аннулирована",
    "under_review": "на рассмотрении", "upheld": "обоснована", "dismissed": "отклонена",
    "moderation_result": "результат модерации", "bid_outbid": "ставка перебита", "auction_end": "окончание торгов",
    "payment": "оплата", "complaint_decision": "решение по жалобе",
    "sent": "отправлено", "delivered": "доставлено", "undelivered": "не доставлено",
    "classic": "классический", "dutch": "голландский", "buy_now": "купить сейчас",
}


# названия видов уведомлений в списке уведомлений (как на макете)
CHIPS: dict = {
    "moderation_result": "результатМодерации", "bid_outbid": "ставкаПеребита", "auction_end": "окончаниеТоргов",
    "payment": "оплата", "complaint_decision": "решениеПоЖалобе",
}
# какие адреса подсвечивают пункт меню (страница торгов относится к каталогу, жалоба – к оплатам)
ACTIVE_PREFIXES: dict = {"/catalog": ("/catalog", "/auction"), "/payments": ("/payments", "/complaint")}


def create(login_window, lock, secret=None) -> Flask:
    app = Flask("auction", template_folder=str(Path(__file__).parent / "templates"))
    app.secret_key = secret or os.urandom(24)

    main = login_window.main
    user_session = main.user_session
    catalog, seller, payments = main.catalog, main.seller_window, main.payments
    notifications, panel = main.notifications, main.panel
    bidding, complaint = catalog.bidding, payments.complaint
    recommendations = getattr(main, "recommendations_window", None)
    windows = [login_window, main, catalog, seller, payments, notifications, panel, bidding, complaint]
    if recommendations is not None:
        windows.append(recommendations)
    # общий размер загрузки: все фотографии лота и поля формы
    app.config["MAX_CONTENT_LENGTH"] = int((seller.controller.max_photos * seller.photo_storage.max_size_mb + 1)
                                           * 1024 * 1024)

    @app.template_filter("rub")
    def _rub(value):
        return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ") + " руб."

    @app.template_filter("label")
    def _label(value):
        return LABELS.get(value, value)

    @app.template_filter("chip")
    def _chip(value):
        return CHIPS.get(value, value)

    @app.template_filter("time_short")
    def _time_short(value):
        return value.strftime("%d.%m %H:%M") if value else ""

    @app.template_filter("decimal")
    def _decimal(value):
        return f"{value:g}".replace(".", ",")

    @app.template_filter("short_name")
    def _short_name(value):
        """«Иван Иванов» -> «Иванов И.»."""
        words = (value or "").split()
        return f"{words[-1]} {words[0][0]}." if len(words) > 1 else (value or "")

    @app.template_filter("first_name")
    def _first_name(value):
        words = (value or "").split()
        return words[0] if words else ""

    @app.template_filter("remaining")
    def _remaining(value):
        """Сколько осталось до времени: «1 д 4 ч», «1 ч 05 мин», «12 мин»."""
        minutes = max(int((value - datetime.now()).total_seconds() // 60), 0)
        days, rest = divmod(minutes, 1440)
        hours, mins = divmod(rest, 60)
        if days:
            return f"{days} д {hours} ч"
        if hours:
            return f"{hours} ч" + (f" {mins:02d} мин" if mins else "")
        return f"{mins} мин"

    @app.template_global("is_active")
    def _is_active(url):
        prefixes = ACTIVE_PREFIXES.get(url, (url,))
        return any(request.path.startswith(prefix) for prefix in prefixes)

    @app.before_request
    def on_request_start():
        lock.acquire()            # окна общие для всех пользователей, поэтому запросы обрабатываются по одному
        g.lock_taken = True
        if "sid" not in session:
            session["sid"] = uuid.uuid4().hex
        user_session.id = session["sid"]
        for window in windows:
            window.error = ""
        complaint.message = ""

    @app.teardown_request
    def on_request_end(_error):
        if g.pop("lock_taken", False):
            lock.release()

    def show(template: str, **values):
        return render_template(template, menu=main._items(), user=user_session.current_user, **values)

    def access(function):
        @wraps(function)
        def wrapper(*a, **k):
            if user_session.current_user is None:
                return redirect("/login")
            try:
                return function(*a, **k)
            except AccessDenied:
                return redirect("/home")
        return wrapper

    def number(field: str):
        try:
            return float(request.form.get(field, "").replace(",", ".").strip())
        except ValueError:
            return None

    # ---- LoginWindow ----
    def login_template():
        return render_template("login_page.html", window=login_window, form=request.form,
                               roles=[Role.SELLER, Role.BUYER], menu=[], user=None)

    @app.get("/")
    def index():
        return redirect("/home" if user_session.current_user is not None else "/login")

    @app.get("/login")
    def login_page():
        if user_session.current_user is not None:
            return redirect("/home")
        return login_template()

    @app.post("/login")
    def log_in():
        if login_window.log_in(request.form.get("login", ""), request.form.get("password", "")) is None:
            return login_template()
        return redirect("/home")

    @app.post("/register")
    def register():
        try:
            role = Role(request.form.get("role", ""))
        except ValueError:
            role = None
        result = login_window.register(
            request.form.get("full_name", ""), request.form.get("contact_data", ""),
            request.form.get("login", ""), request.form.get("password", ""), role)
        if result is None:
            return login_template()
        return redirect("/home")

    # ---- MainWindow ----
    @app.get("/home")
    @access
    def home():
        return show("main.html", window=main.show(), unconfirmed=notifications._count())

    @app.get("/logout")
    def log_out():
        main.log_out()
        return redirect("/login")

    # ---- фотографии лотов ----
    @app.get("/uploads/<path:file_name>")
    def uploads(file_name):
        return send_from_directory(os.path.abspath(seller.photo_storage.directory), file_name)

    # ---- CatalogWindow ----
    @app.get("/catalog")
    @access
    def open_catalog():
        window = main.open_catalog()
        category_id = request.args.get("category", type=int)
        if category_id:
            window.find_lots(next((c for c in window.categories if c.id == category_id), None))
        return show("catalog.html", window=window)

    # ---- AuctionWindow / AutoBidWindow ----
    def auction_page():
        return show("bidding.html", window=bidding, auto=hasattr(bidding, "set_limit"),
                    is_buyer=user_session.current_user.role == Role.BUYER,
                    is_open=bidding.auction.status == AuctionStatus.OPEN)

    @app.get("/auction/<int:lot_id>")
    @access
    def open_lot(lot_id):
        if request.args.get("retry") and bidding._restore(lot_id):
            bidding._refresh()
            return auction_page()
        if catalog.open_lot(lot_id) is None:
            window = main.open_catalog()
            window.error = catalog.error
            return show("catalog.html", window=window)
        return auction_page()

    def after_bid_action(lot_id):
        """Общий конец обработчиков ставки и лимита: при ошибке показываем страницу торгов с сообщением."""
        if bidding.error:
            error = bidding.error
            bidding._refresh()
            bidding.show_error(error)
            return auction_page()
        return redirect(f"/auction/{lot_id}?retry=1")

    @app.post("/auction/<int:lot_id>/bid")
    @access
    def place_bid(lot_id):
        if not bidding._restore(lot_id):
            return redirect(f"/auction/{lot_id}")
        amount = number("amount")
        if amount is None:
            bidding.show_error("Введите сумму числом")
        else:
            bidding.enter_bid(amount)
        return after_bid_action(lot_id)

    @app.post("/auction/<int:lot_id>/limit")
    @access
    def set_bid_limit(lot_id):
        if not hasattr(bidding, "set_limit") or not bidding._restore(lot_id):
            return redirect(f"/auction/{lot_id}")
        limit = number("max_amount")
        if limit is None:
            bidding.show_error("Введите сумму числом")
        else:
            bidding.set_limit(limit)
        return after_bid_action(lot_id)

    @app.get("/auction/<int:lot_id>/price")
    @access
    def price(lot_id):
        if not bidding._restore(lot_id):
            abort(404)
        bidding._refresh()
        auction = bidding.auction
        return jsonify({"price": bidding.current_price, "min_bid": auction.min_bid(),
                        "status": LABELS.get(auction.status.value), "bid_count": len(auction.bids)})

    # ---- SellerWindow / SellerFormatWindow ----
    @app.get("/my-lots")
    @access
    def my_lots():
        return show("seller.html", window=main.open_my_lots())

    @app.get("/my-lots/<int:lot_id>/track")
    @access
    def track(lot_id):
        window = main.open_my_lots()
        window.track_auction(lot_id)
        return show("seller.html", window=window)

    @app.post("/my-lots/new")
    @access
    def new_lot():
        window = main.open_my_lots()
        window.form = request.form.to_dict()
        window.files = request.files.getlist("photos")
        if hasattr(window, "choose_format"):
            window.choose_format(request.form.get("format", "classic"))
        if window.send_lot() is None:
            return show("seller.html", window=window)
        return redirect("/my-lots")

    @app.errorhandler(413)
    def too_large(_error):
        if user_session.current_user is None:
            return "Слишком большой запрос", 413
        window = main.open_my_lots()
        window.error = "Фотографии слишком большие: общий размер не должен превышать допустимый"
        return show("seller.html", window=window), 413

    # ---- PaymentWindow / ComplaintWindow ----
    @app.get("/payments")
    @access
    def my_payments():
        return show("payments.html", window=main.open_payments())

    @app.post("/payments/<int:payment_id>/pay")
    @access
    def pay(payment_id):
        window = main.open_payments()
        window.pay(payment_id)
        if window.error:
            return show("payments.html", window=window)
        return redirect("/payments")

    @app.get("/complaint")
    @access
    def open_complaint():
        window = main.open_payments()
        if window.open_complaint(request.args.get("payment", type=int) or 0) is None:
            window.error = window.error or "Сделка не найдена"
            return show("payments.html", window=window)
        return show("complaint.html", window=complaint)

    @app.post("/complaint")
    @access
    def send_complaint():
        if not complaint._restore(request.args.get("payment", type=int) or 0):
            return redirect("/payments")
        complaint.send_complaint(request.form.get("text", ""))
        return show("complaint.html", window=complaint)

    # ---- NotificationsWindow ----
    @app.get("/notifications")
    @access
    def my_notifications():
        return show("notifications.html", window=main.open_notifications())

    @app.post("/notifications/confirm-all")
    @access
    def confirm_all():
        window = main.open_notifications()
        window.confirm_all()
        return show("notifications.html", window=window)

    @app.post("/notifications/<int:notification_id>/confirm")
    @access
    def confirm(notification_id):
        window = main.open_notifications()
        window.confirm_receipt(notification_id)
        return show("notifications.html", window=window)

    # ---- ModeratorPanel ----
    def after_panel_action(action):
        window = main.open_moderator_panel()   # проверка роли
        action(window)
        if window.error:
            return show("moderation.html", window=window)
        return redirect("/moderation")

    @app.get("/moderation")
    @access
    def moderator_panel_page():
        return show("moderation.html", window=main.open_moderator_panel())

    @app.post("/moderation/lot/<int:lot_id>/approve")
    @access
    def approve(lot_id):
        return after_panel_action(lambda window: window.approve_lot(lot_id))

    @app.post("/moderation/lot/<int:lot_id>/reject")
    @access
    def reject_lot(lot_id):
        return after_panel_action(lambda window: window.reject_lot(lot_id, request.form.get("comment", "")))

    @app.post("/moderation/complaint/<int:complaint_id>/block")
    @access
    def block(complaint_id):
        return after_panel_action(lambda window: window.block_user(complaint_id))

    @app.post("/moderation/complaint/<int:complaint_id>/withdraw")
    @access
    def withdraw_lot(complaint_id):
        return after_panel_action(lambda window: window.withdraw_lot(complaint_id))

    @app.post("/moderation/complaint/<int:complaint_id>/dismiss")
    @access
    def dismiss(complaint_id):
        return after_panel_action(lambda window: window.dismiss_complaint(complaint_id))

    # ---- RecommendationsWindow (направление) ----
    if recommendations is not None:
        @app.get("/recommendations")
        @access
        def my_recommendations():
            return show("recommendations.html", window=main.open_recommendations())

        @app.get("/recommendations/open/<int:lot_id>")
        @access
        def open_recommended_lot(lot_id):
            if recommendations.open_lot(lot_id) is None:
                return show("recommendations.html", window=main.open_recommendations())
            return auction_page()

    return app
