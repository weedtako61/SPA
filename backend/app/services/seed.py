from __future__ import annotations

from datetime import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import immediate_session
from app.models import Addon, Master, MasterSchedule, PromoVideo, Room, SalonSettings, Service, ServiceCategory, master_services, service_addons, service_rooms


async def _get_or_create(session: AsyncSession, model: Any, criteria: dict[str, Any], defaults: dict[str, Any]) -> Any:
    row = await session.scalar(select(model).filter_by(**criteria))
    if row is None:
        row = model(**criteria, **defaults)
        session.add(row)
        await session.flush()
    return row


async def _link(session: AsyncSession, table: Any, **values: int) -> None:
    await session.execute(sqlite_insert(table).values(**values).on_conflict_do_nothing())


async def seed_reference_data() -> None:
    """Create the initial catalog exactly once; repeated runs are safe."""
    async with immediate_session() as session:
        category_data = [
            ("banya", "Бани", "Традиционная русская баня и бережное парение", 10),
            ("hammam", "Хаммам", "Влажное тепло и восточные очищающие ритуалы", 20),
            ("sauna", "Сауны", "Сухой жар и аромат кедра", 30),
            ("spa", "SPA-ритуалы", "Контрастные и восстановительные программы", 40),
        ]
        categories: dict[str, ServiceCategory] = {}
        for slug, title, description, order in category_data:
            categories[slug] = await _get_or_create(
                session, ServiceCategory, {"slug": slug},
                {"title": title, "description": description, "sort_order": order},
            )

        room_data = [
            ("Парная № 1", "banya", 90, 35, 4),
            ("Парная № 2", "banya", 90, 35, 4),
            ("Восточный хаммам", "hammam", 45, 100, 3),
            ("Кедровая сауна", "sauna", 85, 15, 4),
            ("Термальная зона", "spa_room", 38, 60, 2),
        ]
        rooms: dict[str, Room] = {}
        for name, zone, temp, humidity, capacity in room_data:
            rooms[name] = await _get_or_create(
                session, Room, {"name": name},
                {"zone_type": zone, "temp_c": temp, "humidity_pct": humidity,
                 "capacity": capacity, "is_active": True},
            )

        service_data = [
            ("russkaya-banya-s-pareniem", "banya", "Русская баня с парением",
             "Мягкий прогрев, работа веником и глубокое расслабление",
             "Традиционный банный ритуал с индивидуальным парением, ароматным настоем трав и временем для отдыха.",
             90, 30, 900000, True, 120, True, 10,
             ["Парная № 1", "Парная № 2"], ["Пихтовый веник", "Медово-солевой уход"]),
            ("korolevskiy-hammam", "hammam", "Королевский хаммам с пилингом кесе",
             "Восточный ритуал очищения в облаке тёплого пара",
             "Прогрев в хаммаме, традиционное очищение рукавичкой кесе и бережное завершение ритуала.",
             75, 20, 750000, True, 90, True, 20,
             ["Восточный хаммам"], ["Пилинг кесе", "Арома-масло"]),
            ("kedrovaya-sauna", "sauna", "Кедровая сауна",
             "Сухой жар, древесные ароматы и тишина",
             "Сеанс в кедровой сауне с паузами на охлаждение и восстановление дыхания.",
             60, 15, 450000, False, 60, True, 30,
             ["Кедровая сауна"], ["Арома-масло"]),
            ("termalnyy-kontrast", "spa", "Термальный контраст",
             "Сочетание тёплой воды и мягкого охлаждения",
             "Контрастный термальный ритуал с индивидуальным темпом и временем для отдыха.",
             50, 20, 520000, False, 60, False, 40,
             ["Термальная зона"], ["Арома-масло"]),
        ]
        services: dict[str, Service] = {}
        for (slug, category, title, short_desc, description, duration, buffer, price,
             requires_master, lead, featured, order, _, _) in service_data:
            services[slug] = await _get_or_create(
                session, Service, {"slug": slug},
                {"category_id": categories[category].id, "title": title,
                 "short_desc": short_desc, "description": description,
                 "duration_min": duration, "buffer_min": buffer, "price_minor": price,
                 "requires_master": requires_master, "min_lead_minutes": lead,
                 "is_featured": featured, "is_active": True, "sort_order": order},
            )

        addon_data = [("Пихтовый веник", 80000, 10), ("Медово-солевой уход", 120000, 15),
                      ("Пилинг кесе", 150000, 15), ("Арома-масло", 90000, 10)]
        addons: dict[str, Addon] = {}
        for title, price, extra in addon_data:
            addons[title] = await _get_or_create(
                session, Addon, {"title": title},
                {"price_minor": price, "extra_duration_min": extra, "is_active": True},
            )

        for spec in service_data:
            slug, *_rest = spec
            rooms_for_service, addons_for_service = spec[-2], spec[-1]
            service = services[slug]
            for room_name in rooms_for_service:
                await _link(session, service_rooms, service_id=service.id, room_id=rooms[room_name].id)
            for addon_name in addons_for_service:
                await _link(session, service_addons, service_id=service.id, addon_id=addons[addon_name].id)

        master_data = [
            ("Александр Волков", "Мастер парения", 9, "Специалист по классическим банным техникам.", ["russkaya-banya-s-pareniem", "kedrovaya-sauna"]),
            ("Мария Белова", "SPA-мастер и хаммамист", 7, "Проводит восточные очищающие и уходовые ритуалы.", ["korolevskiy-hammam", "termalnyy-kontrast"]),
            ("Дмитрий Орлов", "Банный мастер", 6, "Работает с мягким прогревом и индивидуальными программами.", ["russkaya-banya-s-pareniem", "kedrovaya-sauna"]),
            ("Елена Миронова", "SPA-терапевт", 8, "Помогает подобрать спокойный ритм термальных процедур.", ["korolevskiy-hammam", "termalnyy-kontrast"]),
        ]
        for name, specialty, years, bio, service_slugs in master_data:
            master = await _get_or_create(
                session, Master, {"full_name": name},
                {"specialty": specialty, "experience_years": years, "bio": bio, "is_active": True},
            )
            for slug in service_slugs:
                await _link(session, master_services, master_id=master.id, service_id=services[slug].id)
            for weekday in range(7):
                schedule = await session.scalar(select(MasterSchedule.id).where(
                    MasterSchedule.master_id == master.id, MasterSchedule.weekday == weekday))
                if schedule is None:
                    session.add(MasterSchedule(master_id=master.id, weekday=weekday,
                                               start_time=time(10), end_time=time(22)))

        salon = await session.get(SalonSettings, 1)
        if salon is None:
            session.add(SalonSettings(
                id=1, currency=settings.currency, salon_timezone=settings.salon_timezone,
                working_hours={str(day): {"start": "10:00", "end": "22:00", "closed": False}
                               for day in range(7)},
                slot_step_min=30, booking_horizon_days=90, pending_ttl_minutes=15,
                cancel_before_hours=24, auto_confirm=False,
            ))

        video_data = [
            ("hero_ambient", "Атмосфера AQUASPA", "Тихий свет, тепло и вода", 0),
            ("reel_banya", "Русская баня", "Искусство правильного пара", 1),
            ("reel_hammam", "Восточный хаммам", "Ритуал очищения и покоя", 2),
            ("reel_thermal", "Термальные ритуалы", "Баланс тепла и прохлады", 3),
        ]
        for slot_key, title, subtitle, order in video_data:
            await _get_or_create(
                session, PromoVideo, {"slot_key": slot_key},
                {"title": title, "subtitle": subtitle, "video_url": None,
                 "webm_url": None, "poster_url": None, "duration_sec": None,
                 "is_active": False, "sort_order": order},
            )
