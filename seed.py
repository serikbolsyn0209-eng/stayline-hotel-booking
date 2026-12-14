"""Скрипт первичного наполнения базы данных StayLine тестовыми данными."""
from datetime import date, timedelta

from app.database import Base, SessionLocal, engine
from app.i18n.seed_translations import CATEGORY_TRANSLATIONS, PROMO_TRANSLATIONS, ROOM_GALLERIES, ROOM_TRANSLATIONS
from app.models import Booking, BookingItem, Category, Favorite, PromoCode, Review, Room, User
from app.security import get_password_hash
from app.services.booking_service import calculate_item_pricing, recalculate_room_rating


def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).first():
            print("База данных уже содержит данные. Пропуск seed.")
            return

        # 1. Users
        admin_user = User(
            email="admin@stayline.local",
            full_name="Администратор StayLine",
            phone="+7 701 000 00 01",
            hashed_password=get_password_hash("Admin123!"),
            role="admin",
        )
        guest_user = User(
            email="guest@stayline.local",
            full_name="Айдар Сериков",
            phone="+7 707 555 24 89",
            hashed_password=get_password_hash("Guest123!"),
            role="user",
        )
        second_guest = User(
            email="alina@stayline.local",
            full_name="Алина Нурланова",
            phone="+7 705 321 77 10",
            hashed_password=get_password_hash("Guest123!"),
            role="user",
        )
        db.add_all([admin_user, guest_user, second_guest])
        db.flush()

        # 2. Categories
        categories_data = [
            ("Стандарт", "standard", "Лаконичные и уютные номера для комфортного краткосрочного отдыха."),
            ("Комфорт", "comfort", "Увеличенная площадь, эргономичная зона отдыха и улучшенная шумоизоляция."),
            ("Бизнес", "business", "Идеальное решение для деловых поездок: рабочая зона, скоростной Wi-Fi, ранний завтрак."),
            ("Семейный", "family", "Просторные двухкомнатные номера и дополнительные спальные места для всей семьи."),
            ("Люкс", "suite", "Панорамные окна, отдельная гостиная, премиальная косметика и доступ в лаунж-зону."),
            ("Апартаменты", "apartments", "Полноценная мини-кухня, обеденная зона и максимум приватности для длительного проживания."),
        ]
        categories = {}
        for name, slug, desc in categories_data:
            c = Category(name=name, slug=slug, description=desc, translations=CATEGORY_TRANSLATIONS.get(slug, {}))
            db.add(c)
            db.flush()
            categories[slug] = c

        # 3. Rooms (12 realistic rooms)
        rooms_data = [
            ("Стандарт Сингл Классик", "101", "standard", "Уютный одноместный номер с ортопедическим матрасом, светонепроницаемыми шторами и современной душевой кабиной.", 22000, 1, 20.0, 2, "1 полуторная кровать (Queen)", "Вид во внутренний двор", "Wi-Fi,Кондиционер,Телевизор,Сейф", "/static/uploads/room_01.jpg"),
            ("Стандарт Дабл Урбан", "104", "standard", "Светлый номер в спокойных графитово-песочных тонах. Отлично подходит для пары или делового визита на выходные.", 28000, 2, 24.0, 2, "1 двуспальная кровать (King)", "Вид на проспект", "Wi-Fi,Кондиционер,Завтрак,Парковка", "/static/uploads/room_02.jpg"),
            ("Комфорт Твин Сканди", "203", "comfort", "Просторный номер с двумя раздельными кроватями, мягким креслом для чтения и панорамным остеклением.", 35000, 2, 29.0, 3, "2 односпальные кровати", "Вид на городской сквер", "Wi-Fi,Кондиционер,Парковка,Рабочая зона", "/static/uploads/room_03.jpg"),
            ("Комфорт Плюс Терраса", "208", "comfort", "Светлый номер категории Комфорт с выходом на приватный балкон и кофемашиной капсульного типа.", 39500, 2, 32.0, 3, "1 двуспальная кровать (King)", "Вид на парковую аллею", "Wi-Fi,Кондиционер,Завтрак,Бассейн", "/static/uploads/room_04.jpg"),
            ("Бизнес Экзекьютив", "305", "business", "Функциональный номер для продуктивной работы: широкий письменный стол, высокоскоростной оптоволоконный Wi-Fi и гладильная станция.", 44000, 2, 34.0, 4, "1 двуспальная кровать (King)", "Вид на деловой центр", "Wi-Fi,Кондиционер,Рабочая зона,Завтрак,Парковка", "/static/uploads/room_05.jpg"),
            ("Бизнес Премиум Угловой", "312", "business", "Угловой бизнес-номер с естественным освещением с двух сторон, переговорным столиком и бесплатным доступом в фитнес-зону.", 49000, 2, 38.0, 4, "1 двуспальная кровать (King)", "Панорамный вид на город", "Wi-Fi,Кондиционер,Рабочая зона,Бассейн,Парковка", "/static/uploads/room_06.jpg"),
            ("Семейный Дуэт", "401", "family", "Двухкомнатный номер с изолированной спальней и гостиной с раскладным диваном. Максимальный комфорт для родителей и детей.", 56000, 4, 48.0, 5, "1 King + раскладной диван", "Вид на тихий парк", "Wi-Fi,Кондиционер,Завтрак,Парковка,Бассейн", "/static/uploads/room_07.jpg"),
            ("Семейный Гранд Коннект", "406", "family", "Большой семейный номер на 5 гостей с двумя ванными комнатами, мини-холодильником и зоной отдыха.", 64000, 5, 56.0, 5, "1 King + 2 односпальные + софа", "Вид на озеро и парк", "Wi-Fi,Кондиционер,Завтрак,Бассейн,Парковка", "/static/uploads/room_08.jpg"),
            ("Джуниор Люкс Панорама", "502", "suite", "Элегантный люкс с дизайнерским освещением, зоной отдыха, ванной и тропическим душем.", 72000, 2, 52.0, 6, "1 кровать Super King", "Панорамный вид на центр", "Wi-Fi,Кондиционер,Завтрак,Бассейн,Рабочая зона", "/static/uploads/room_09.jpg"),
            ("Представительский Люкс Sky", "601", "suite", "Флагманский люкс на верхнем этаже с просторной гостиной, гардеробной и персональным консьерж-сервисом.", 98000, 3, 74.0, 7, "1 Super King + гостевой диван", "Панорама 180° на город", "Wi-Fi,Кондиционер,Завтрак,Бассейн,Парковка,Рабочая зона", "/static/uploads/room_10.jpg"),
            ("Апартаменты Студио Лофт", "701", "apartments", "Современные апартаменты с полностью оборудованной кухней, индукционной плитой, стиральной машиной и обеденным столом.", 58000, 3, 46.0, 7, "1 King + раскладное кресло", "Вид на набережную", "Wi-Fi,Кондиционер,Рабочая зона,Парковка", "/static/uploads/room_11.jpg"),
            ("Резиденция Апартаменты Делюкс", "705", "apartments", "Двухспальные апартаменты повышенной комфортности для длительного проживания семьи или делегации.", 85000, 4, 68.0, 7, "2 кровати King-size", "Панорамный вид на парк", "Wi-Fi,Кондиционер,Завтрак,Бассейн,Парковка,Рабочая зона", "/static/uploads/room_12.jpg"),
        ]
        rooms = []
        for title, num, slug, desc, price, cap, area, floor, bed, view, amen, img in rooms_data:
            r = Room(
                title=title,
                room_number=num,
                category_id=categories[slug].id,
                description=desc,
                price_per_night=float(price),
                capacity=cap,
                area_sqm=area,
                floor=floor,
                bed_type=bed,
                view_type=view,
                amenities=amen,
                image_url=img,
                gallery_urls=ROOM_GALLERIES.get(num),
                translations=ROOM_TRANSLATIONS.get(num, {}),
                is_available=True,
            )
            db.add(r)
            db.flush()
            rooms.append(r)

        # 4. Promo codes
        promos = [
            PromoCode(
                code="WELCOME10",
                translations=PROMO_TRANSLATIONS.get("WELCOME10", {}),
                description="Скидка 10% на первое онлайн-бронирование",
                discount_percent=10.0,
                min_order_amount=20000.0,
                valid_until=date.today() + timedelta(days=365),
                max_uses=500,
            ),
            PromoCode(
                code="STAY15",
                translations=PROMO_TRANSLATIONS.get("STAY15", {}),
                description="Скидка 15% при бронировании от 60 000 ₸",
                discount_percent=15.0,
                min_order_amount=60000.0,
                valid_until=date.today() + timedelta(days=180),
                max_uses=200,
            ),
            PromoCode(
                code="VIP20",
                translations=PROMO_TRANSLATIONS.get("VIP20", {}),
                description="Привилегия 20% для бронирований от 120 000 ₸",
                discount_percent=20.0,
                min_order_amount=120000.0,
                valid_until=date.today() + timedelta(days=120),
                max_uses=50,
            ),
        ]
        db.add_all(promos)

        # 5. Reviews (with detailed 4-criterion ratings: cleanliness, comfort, service, location)
        reviews_seed = [
            (guest_user.id, rooms[1].id, 5, 5, 5, 4, 5, "Очень чистый и тихий номер, удобный матрас и быстрое заселение. Обязательно вернёмся."),
            (second_guest.id, rooms[1].id, 4, 5, 4, 4, 4, "Приятный интерьер и хорошее расположение, завтрак понравился."),
            (second_guest.id, rooms[4].id, 5, 5, 5, 5, 4, "Прекрасный рабочий стол и стабильный Wi-Fi — удалось провести все онлайн-встречи без задержек."),
            (guest_user.id, rooms[4].id, 4, 4, 5, 4, 5, "Удобный бизнес-номер, всё продумано до мелочей."),
            (guest_user.id, rooms[6].id, 4, 5, 4, 4, 4, "Просторный семейный номер, детям очень понравился бассейн. Завтрак разнообразный."),
            (second_guest.id, rooms[8].id, 5, 5, 5, 5, 5, "Панорамный вид из Джуниор Люкса потрясающий! Персонал предельно вежлив."),
            (guest_user.id, rooms[9].id, 5, 5, 5, 5, 5, "Представительский Люкс полностью оправдывает свою стоимость. Высокий уровень сервиса."),
            (second_guest.id, rooms[10].id, 4, 4, 4, 4, 5, "Удобно, что есть полноценная кухня и стиральная машина — идеально для командировки на неделю."),
        ]
        for uid, rid, rating, c_clean, c_comf, c_serv, c_loc, comment in reviews_seed:
            db.add(
                Review(
                    user_id=uid,
                    room_id=rid,
                    rating=rating,
                    cleanliness_rating=c_clean,
                    comfort_rating=c_comf,
                    service_rating=c_serv,
                    location_rating=c_loc,
                    comment=comment,
                )
            )
        db.commit()

        for r in rooms:
            recalculate_room_rating(db, r.id)

        # 6. Sample Bookings (past completed + upcoming confirmed)
        ci1 = date.today() + timedelta(days=5)
        co1 = date.today() + timedelta(days=8)
        n1, ex1, tot1 = calculate_item_pricing(rooms[4].price_per_night, ci1, co1, include_breakfast=True)
        b1 = Booking(
            booking_code="SL-2612-A1B2C3",
            user_id=guest_user.id,
            guest_name=guest_user.full_name,
            guest_email=guest_user.email,
            guest_phone=guest_user.phone,
            special_requests="Тихий этаж, заезд после 15:00.",
            promo_code_used="WELCOME10",
            subtotal_price=tot1,
            discount_amount=round(tot1 * 0.10, 2),
            total_price=round(tot1 * 0.90, 2),
            status="confirmed",
        )
        db.add(b1)
        db.flush()
        db.add(
            BookingItem(
                booking_id=b1.id,
                room_id=rooms[4].id,
                check_in=ci1,
                check_out=co1,
                nights=n1,
                guests_count=2,
                price_per_night=rooms[4].price_per_night,
                extras_price=ex1,
                include_breakfast=True,
                line_total=tot1,
            )
        )

        ci2 = date.today() + timedelta(days=10)
        co2 = date.today() + timedelta(days=12)
        n2, ex2, tot2 = calculate_item_pricing(rooms[8].price_per_night, ci2, co2, include_transfer=True)
        b2 = Booking(
            booking_code="SL-2612-K9M4P2",
            user_id=second_guest.id,
            guest_name=second_guest.full_name,
            guest_email=second_guest.email,
            guest_phone=second_guest.phone,
            subtotal_price=tot2,
            discount_amount=0.0,
            total_price=tot2,
            status="confirmed",
        )
        db.add(b2)
        db.flush()
        db.add(
            BookingItem(
                booking_id=b2.id,
                room_id=rooms[8].id,
                check_in=ci2,
                check_out=co2,
                nights=n2,
                guests_count=2,
                price_per_night=rooms[8].price_per_night,
                extras_price=ex2,
                include_transfer=True,
                line_total=tot2,
            )
        )

        # Favorites
        db.add(Favorite(user_id=guest_user.id, room_id=rooms[8].id))
        db.add(Favorite(user_id=guest_user.id, room_id=rooms[9].id))

        db.commit()
        print("База данных StayLine успешно наполнена тестовыми данными!")
        print("Администратор: admin@stayline.local / Admin123!")
        print("Гость:         guest@stayline.local / Guest123!")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
