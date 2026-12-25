# -*- coding: utf-8 -*-
"""Мировые события битвы за территорию: генерация, эффекты и выдача для карты."""

from datetime import datetime, timedelta
import json
import random
import sys

from sqlalchemy.exc import IntegrityError


MINOR_SLOT_HOURS = 4
HISTORY_LIMIT = 20
KEEP_EVENTS = 120
TERRITORY_MAX_STRENGTH = 5000

# Потолки суммарного влияния мировых эффектов на один удар.
WORLD_ATTACK_PCT_MIN = -30.0
WORLD_ATTACK_PCT_MAX = 25.0
WORLD_DEFENSE_PCT_MIN = -30.0
WORLD_DEFENSE_PCT_MAX = 25.0
WORLD_NUMS_PCT_MIN = -20.0
WORLD_NUMS_PCT_MAX = 25.0


def _app_module():
    """Модуль с db и моделями (при `python app.py` это __main__, не дубликат app)."""
    import app as app_module
    main = sys.modules.get('__main__')
    if main is not None and getattr(main, '__file__', None) == getattr(app_module, '__file__', None):
        return main
    return app_module


def _db():
    return _app_module().db


def _models():
    m = _app_module()
    return m


def current_minor_slot_key(now=None):
    now = now or datetime.now()
    hour = (now.hour // MINOR_SLOT_HOURS) * MINOR_SLOT_HOURS
    return 'minor:%s:%02d' % (now.strftime('%Y-%m-%d'), hour)


def current_major_slot_key(now=None):
    now = now or datetime.now()
    return 'major:%s' % now.strftime('%Y-%m-%d')


def _join_ru(items):
    items = [str(x) for x in items if x]
    if not items:
        return ''
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return items[0] + ' и ' + items[1]
    return ', '.join(items[:-1]) + ' и ' + items[-1]


def _clamp_int(value, lo, hi):
    return max(lo, min(hi, int(value)))


def _region_maps():
    m = _models()
    configs = m.TerritoryRegionConfig.query.all()
    locked = {c.region_index for c in configs if c.is_locked}
    names = {c.region_index: (c.display_name or ('Область %s' % (c.region_index + 1))) for c in configs}
    states = m.TerritoryRegionState.query.all()
    return locked, names, states


def _unlocked_states(locked, states):
    return [s for s in states if s.region_index not in locked]


def _owned_with_strength(locked, states):
    return [
        s for s in states
        if s.region_index not in locked and s.owner_clan_id and int(s.strength or 0) > 0
    ]


def _region_name(names, region_index):
    return names.get(region_index) or ('Область %s' % (int(region_index) + 1))


def _clan_by_id(clan_id):
    if not clan_id:
        return None
    return _models().Clan.query.get(clan_id)


def _clan_name(clan_id):
    clan = _clan_by_id(clan_id)
    return clan.name if clan and clan.name else 'неизвестный клан'


def _playable_users():
    m = _models()
    return m.User.query.filter(m.User.is_admin.is_(False)).all()


def _clan_members(clan_id):
    if not clan_id:
        return []
    m = _models()
    return m.User.query.filter(m.User.clan_id == clan_id, m.User.is_admin.is_(False)).all()


def _change_strength(state, new_value):
    old = int(state.strength or 0)
    new_value = _clamp_int(new_value, 0, TERRITORY_MAX_STRENGTH)
    state.strength = new_value
    return old, new_value


def _reduce_strength_pct(state, pct):
    old = int(state.strength or 0)
    if old <= 0:
        return old, old, 0
    loss = max(1, int(round(old * float(pct) / 100.0)))
    _, new_value = _change_strength(state, old - loss)
    return old, new_value, old - new_value


def _reduce_strength_flat(state, amount):
    old = int(state.strength or 0)
    if old <= 0:
        return old, old, 0
    _, new_value = _change_strength(state, old - max(1, int(amount)))
    return old, new_value, old - new_value


def _raise_strength(state, amount=None, pct=None):
    old = int(state.strength or 0)
    if old >= TERRITORY_MAX_STRENGTH:
        return old, old, 0
    if pct is not None:
        gain = max(1, int(round(max(old, 1) * float(pct) / 100.0)))
    else:
        gain = max(1, int(amount or 0))
    _, new_value = _change_strength(state, old + gain)
    return old, new_value, new_value - old


def _steal_nums(user, pct=None, flat=None, min_amt=0, max_amt=None):
    bal = int(user.nums_balance or 0)
    if bal <= 0:
        return 0
    if flat is not None:
        amt = int(flat)
    else:
        amt = int(round(bal * float(pct or 0) / 100.0))
        if min_amt and bal >= min_amt:
            amt = max(amt, int(min_amt))
    if max_amt is not None:
        amt = min(amt, int(max_amt))
    amt = min(max(0, amt), bal)
    user.nums_balance = bal - amt
    return amt


def _grant_nums(user, amount):
    amt = max(0, int(amount))
    user.nums_balance = int(user.nums_balance or 0) + amt
    return amt


def _event_max_energy(user):
    """Максимум энергии без запросов снаряжения: для массовых событий важна скорость."""
    m = _models()
    base = int(getattr(m, 'USER_BASE_ENERGY', 15) or 15) + int(user.energy_skill or 0)
    cur = user.current_energy
    if cur is None:
        return max(1, base)
    return max(1, base, int(cur))


def _event_refill_energy(user):
    """То же правило восстановления, что у игрока, но без тяжёлого пересчёта экипировки."""
    max_e = _event_max_energy(user)
    now = datetime.now()
    last = user.energy_last_refill_at
    if last is None:
        if user.current_energy is None:
            user.current_energy = max_e
        user.energy_last_refill_at = now
        return max_e
    elapsed_min = (now - last).total_seconds() / 60.0
    intervals = int(elapsed_min // 30)
    if intervals > 0:
        per_interval = max(1, round(max_e * 0.2))
        cur = user.current_energy if user.current_energy is not None else max_e
        user.current_energy = min(max_e, int(cur) + intervals * per_interval)
        user.energy_last_refill_at = last + timedelta(minutes=intervals * 30)
    return max_e


def _change_energy(user, delta):
    max_e = _event_refill_energy(user)
    cur = user.current_energy if user.current_energy is not None else max_e
    cur = max(0, int(cur))
    new_val = _clamp_int(cur + int(delta), 0, max_e)
    user.current_energy = new_val
    return new_val - cur


def _pick(seq, k):
    seq = list(seq)
    if not seq or k <= 0:
        return []
    k = min(k, len(seq))
    return random.sample(seq, k)


def _previous_event_type(severity):
    m = _models()
    row = (
        m.TerritoryWorldEvent.query
        .filter_by(severity=severity)
        .order_by(m.TerritoryWorldEvent.created_at.desc(), m.TerritoryWorldEvent.id.desc())
        .first()
    )
    return row.event_type if row else None


# --- Мелкие события ---

def _event_drought_local(ctx):
    pool = _owned_with_strength(ctx['locked'], ctx['states'])
    chosen = _pick(pool, random.randint(2, 3))
    if len(chosen) < 2:
        return None
    pct = random.randint(10, 16)
    names = []
    details = []
    for state in chosen:
        old, new_value, lost = _reduce_strength_pct(state, pct)
        if lost <= 0:
            continue
        names.append(_region_name(ctx['names'], state.region_index))
        details.append({'region_index': state.region_index, 'from': old, 'to': new_value})
    if len(names) < 2:
        return None
    return {
        'title': 'Засуха',
        'tone': 'negative',
        'message': 'Засуха в областях %s: защита этих земель ослабла на %s%%.' % (_join_ru(names), pct),
        'payload': {'pct': pct, 'regions': details},
    }


def _event_raid_bandits(ctx):
    pool = [s for s in _unlocked_states(ctx['locked'], ctx['states']) if s.owner_clan_id]
    if not pool:
        return None
    random.shuffle(pool)
    for state in pool:
        members = _clan_members(state.owner_clan_id)
        if not members:
            continue
        stolen_total = 0
        victims = 0
        pct = random.randint(5, 8)
        for user in members:
            taken = _steal_nums(user, pct=pct, min_amt=6, max_amt=70)
            if taken:
                stolen_total += taken
                victims += 1
        region = _region_name(ctx['names'], state.region_index)
        clan = _clan_name(state.owner_clan_id)
        if stolen_total <= 0:
            return {
                'title': 'Налёт разбойников',
                'tone': 'negative',
                'message': 'Разбойники напали на %s, но казна жителей клана «%s» оказалась пуста.' % (region, clan),
                'payload': {'region_index': state.region_index, 'clan_id': state.owner_clan_id, 'stolen_total': 0},
            }
        return {
            'title': 'Налёт разбойников',
            'tone': 'negative',
            'message': (
                'Налёт на %s: разбойники отобрали Нумы у жителей клана «%s». '
                'Пострадали %s чел., всего снято %s Нумов.'
            ) % (region, clan, victims, stolen_total),
            'payload': {
                'region_index': state.region_index,
                'clan_id': state.owner_clan_id,
                'pct': pct,
                'victims': victims,
                'stolen_total': stolen_total,
            },
        }
    return None


def _event_garrison_fatigue(ctx):
    clans = [c for c in ctx['clans'] if _clan_members(c.id)]
    if not clans:
        return None
    clan = random.choice(clans)
    members = _clan_members(clan.id)
    changed = 0
    for user in members:
        if _change_energy(user, -2) < 0:
            changed += 1
    if changed <= 0:
        return None
    return {
        'title': 'Усталость гарнизона',
        'tone': 'negative',
        'message': 'Дозоры клана «%s» выбились из сил: каждый участник потерял 2 энергии.' % clan.name,
        'payload': {'clan_id': clan.id, 'energy_delta': -2, 'affected': changed},
    }


def _event_pickpockets(ctx):
    rich = [u for u in ctx['users'] if int(u.nums_balance or 0) > 0]
    chosen = _pick(rich, random.randint(3, 6))
    if len(chosen) < 2:
        return None
    stolen_total = 0
    for user in chosen:
        stolen_total += _steal_nums(user, flat=random.randint(15, 40))
    if stolen_total <= 0:
        return None
    return {
        'title': 'Карманники на ярмарке',
        'tone': 'negative',
        'message': 'На ярмарке орудовали карманники: несколько путников лишились Нумов, всего пропало %s.' % stolen_total,
        'payload': {'victims': len(chosen), 'stolen_total': stolen_total},
    }


def _event_light_rain(ctx):
    pool = [
        s for s in _unlocked_states(ctx['locked'], ctx['states'])
        if s.owner_clan_id and int(s.strength or 0) < TERRITORY_MAX_STRENGTH
    ]
    chosen = _pick(pool, 2)
    if len(chosen) < 2:
        return None
    names = []
    details = []
    for state in chosen:
        gain = random.randint(45, 90)
        old, new_value, added = _raise_strength(state, amount=gain)
        if added <= 0:
            continue
        names.append(_region_name(ctx['names'], state.region_index))
        details.append({'region_index': state.region_index, 'from': old, 'to': new_value})
    if len(names) < 2:
        return None
    return {
        'title': 'Благодатный дождь',
        'tone': 'positive',
        'message': 'Дождь напоил земли %s: защита этих областей окрепла.' % _join_ru(names),
        'payload': {'regions': details},
    }


def _event_good_hunt(ctx):
    clans = [c for c in ctx['clans'] if _clan_members(c.id)]
    if not clans:
        return None
    clan = random.choice(clans)
    members = _clan_members(clan.id)
    gift = random.randint(25, 45)
    for user in members:
        _grant_nums(user, gift)
    return {
        'title': 'Удачная охота',
        'tone': 'positive',
        'message': 'Охотники клана «%s» вернулись с добычей: каждый участник получил %s Нумов.' % (clan.name, gift),
        'payload': {'clan_id': clan.id, 'gift': gift, 'members': len(members)},
    }


def _event_fog(ctx):
    pool = _unlocked_states(ctx['locked'], ctx['states'])
    chosen = _pick(pool, 2)
    if len(chosen) < 2:
        return None
    names = [_region_name(ctx['names'], s.region_index) for s in chosen]
    hours = 3
    effects = [
        {
            'effect_type': 'region_attack_pct',
            'target_region_index': s.region_index,
            'value': -12.0,
            'hours': hours,
        }
        for s in chosen
    ]
    return {
        'title': 'Густой туман',
        'tone': 'mixed',
        'message': 'Туман над %s: атаки по этим землям слабее на 12%% в течение %s часов.' % (_join_ru(names), hours),
        'payload': {'regions': [s.region_index for s in chosen], 'hours': hours},
        'effects': effects,
    }


def _event_tailwind(ctx):
    clans = [c for c in ctx['clans'] if _clan_members(c.id)]
    if not clans:
        return None
    clan = random.choice(clans)
    hours = 3
    return {
        'title': 'Попутный ветер',
        'tone': 'positive',
        'message': 'Попутный ветер для клана «%s»: защита своих земель сильнее на 10%% в течение %s часов.' % (clan.name, hours),
        'payload': {'clan_id': clan.id, 'hours': hours},
        'effects': [{
            'effect_type': 'clan_defense_pct',
            'target_clan_id': clan.id,
            'value': 10.0,
            'hours': hours,
        }],
    }


def _event_small_fire(ctx):
    pool = _owned_with_strength(ctx['locked'], ctx['states'])
    if not pool:
        return None
    state = random.choice(pool)
    loss = random.randint(70, 140)
    old, new_value, lost = _reduce_strength_flat(state, loss)
    if lost <= 0:
        return None
    region = _region_name(ctx['names'], state.region_index)
    clan = _clan_name(state.owner_clan_id)
    return {
        'title': 'Пожар на складах',
        'tone': 'negative',
        'message': 'Пожар в %s: укрепления клана «%s» потеряли %s защиты.' % (region, clan, lost),
        'payload': {'region_index': state.region_index, 'from': old, 'to': new_value, 'lost': lost},
    }


def _event_found_cache(ctx):
    chosen = _pick(ctx['users'], random.randint(2, 4))
    if len(chosen) < 2:
        return None
    gift = random.randint(30, 60)
    for user in chosen:
        _grant_nums(user, gift)
    return {
        'title': 'Найденный тайник',
        'tone': 'positive',
        'message': 'Путники нашли тайник у старой дороги: несколько жителей получили по %s Нумов.' % gift,
        'payload': {'gift': gift, 'count': len(chosen)},
    }


def _event_merchant_visit(ctx):
    pool = [s for s in _unlocked_states(ctx['locked'], ctx['states']) if s.owner_clan_id]
    if not pool:
        return None
    state = random.choice(pool)
    members = _clan_members(state.owner_clan_id)
    if not members:
        return None
    gift = random.randint(20, 35)
    for user in members:
        _grant_nums(user, gift)
    region = _region_name(ctx['names'], state.region_index)
    clan = _clan_name(state.owner_clan_id)
    return {
        'title': 'Купеческий обоз',
        'tone': 'positive',
        'message': 'Купцы прибыли в %s и одарили жителей клана «%s»: каждый получил %s Нумов.' % (region, clan, gift),
        'payload': {'region_index': state.region_index, 'clan_id': state.owner_clan_id, 'gift': gift},
    }


def _event_wolves(ctx):
    pool = _owned_with_strength(ctx['locked'], ctx['states'])
    if not pool:
        return None
    state = random.choice(pool)
    pct = random.randint(7, 11)
    old, new_value, lost = _reduce_strength_pct(state, pct)
    if lost <= 0:
        return None
    region = _region_name(ctx['names'], state.region_index)
    return {
        'title': 'Волки у границ',
        'tone': 'negative',
        'message': 'Волки рыщут у %s: дозор ослаб, защита области снизилась на %s.' % (region, lost),
        'payload': {'region_index': state.region_index, 'from': old, 'to': new_value, 'pct': pct},
    }


def _event_night_watch(ctx):
    pool = [
        s for s in _unlocked_states(ctx['locked'], ctx['states'])
        if s.owner_clan_id and int(s.strength or 0) < TERRITORY_MAX_STRENGTH
    ]
    if not pool:
        return None
    state = random.choice(pool)
    old, new_value, added = _raise_strength(state, amount=random.randint(50, 100))
    if added <= 0:
        return None
    region = _region_name(ctx['names'], state.region_index)
    clan = _clan_name(state.owner_clan_id)
    return {
        'title': 'Крепкий ночной дозор',
        'tone': 'positive',
        'message': 'Дозор клана «%s» укрепил %s: защита выросла на %s.' % (clan, region, added),
        'payload': {'region_index': state.region_index, 'from': old, 'to': new_value},
    }


def _event_wandering_healer(ctx):
    tired = []
    for user in ctx['users']:
        max_e = _event_refill_energy(user)
        cur = user.current_energy if user.current_energy is not None else max_e
        if int(cur or 0) < max_e:
            tired.append(user)
    chosen = _pick(tired, random.randint(4, 8))
    if len(chosen) < 2:
        return None
    restored = 0
    for user in chosen:
        if _change_energy(user, 3) > 0:
            restored += 1
    if restored <= 0:
        return None
    return {
        'title': 'Странствующий лекарь',
        'tone': 'positive',
        'message': 'По землям прошёл лекарь и вернул силы уставшим путникам: несколько жителей восстановили 3 энергии.',
        'payload': {'affected': restored, 'energy_delta': 3},
    }


# --- Крупные события ---

def _event_great_drought(ctx):
    pool = _owned_with_strength(ctx['locked'], ctx['states'])
    if len(pool) < 3:
        return None
    pct = random.randint(18, 24)
    affected = 0
    for state in pool:
        _, _, lost = _reduce_strength_pct(state, pct)
        if lost:
            affected += 1
    if affected <= 0:
        return None
    return {
        'title': 'Великая засуха',
        'tone': 'negative',
        'message': 'Великая засуха охватила занятые земли: защита всех удерживаемых областей ослабла на %s%%.' % pct,
        'payload': {'pct': pct, 'affected': affected},
    }


def _event_barbarian_invasion(ctx):
    owned = {}
    for state in _unlocked_states(ctx['locked'], ctx['states']):
        if state.owner_clan_id:
            owned.setdefault(state.owner_clan_id, []).append(state)
    candidates = [(cid, regs) for cid, regs in owned.items() if regs and _clan_members(cid)]
    if not candidates:
        return None
    clan_id, regions = max(candidates, key=lambda item: (len(item[1]), sum(int(s.strength or 0) for s in item[1])))
    pct = 22
    lost_total = 0
    for state in regions:
        _, _, lost = _reduce_strength_pct(state, pct)
        lost_total += lost
    stolen_total = 0
    victims = 0
    for user in _clan_members(clan_id):
        taken = _steal_nums(user, pct=8, min_amt=12, max_amt=180)
        if taken:
            stolen_total += taken
            victims += 1
    if lost_total <= 0 and stolen_total <= 0:
        return None
    clan = _clan_name(clan_id)
    return {
        'title': 'Нашествие',
        'tone': 'negative',
        'message': (
            'Нашествие на земли клана «%s»: защита областей упала на %s%%, '
            'жители потеряли Нумы (%s чел., всего %s).'
        ) % (clan, pct, victims, stolen_total),
        'payload': {
            'clan_id': clan_id,
            'pct': pct,
            'lost_strength': lost_total,
            'victims': victims,
            'stolen_total': stolen_total,
        },
    }


def _event_plague(ctx):
    if not ctx['users']:
        return None
    changed = 0
    for user in ctx['users']:
        if _change_energy(user, -4) < 0:
            changed += 1
    if changed <= 0:
        return None
    return {
        'title': 'Мор',
        'tone': 'negative',
        'message': 'Мор прошёл по землям: все участники потеряли 4 энергии.',
        'payload': {'energy_delta': -4, 'affected': changed},
    }


def _event_royal_tax(ctx):
    rich = [u for u in ctx['users'] if int(u.nums_balance or 0) > 0]
    if len(rich) < 2:
        return None
    stolen_total = 0
    victims = 0
    for user in rich:
        taken = _steal_nums(user, pct=6, min_amt=8, max_amt=200)
        if taken:
            stolen_total += taken
            victims += 1
    if stolen_total <= 0:
        return None
    return {
        'title': 'Королевский налог',
        'tone': 'negative',
        'message': 'Королевский налог взыскан со всех жителей: казна забрала часть Нумов у %s участников, всего %s.' % (victims, stolen_total),
        'payload': {'victims': victims, 'stolen_total': stolen_total, 'pct': 6},
    }


def _event_storm(ctx):
    pool = [s for s in _unlocked_states(ctx['locked'], ctx['states']) if int(s.strength or 0) > 0]
    if len(pool) < 3:
        return None
    pct = 12
    affected = 0
    for state in pool:
        _, _, lost = _reduce_strength_pct(state, pct)
        if lost:
            affected += 1
    if affected <= 0:
        return None
    return {
        'title': 'Буря',
        'tone': 'negative',
        'message': 'Буря пронеслась по карте: укрепления областей с защитой повреждены на %s%%.' % pct,
        'payload': {'pct': pct, 'affected': affected},
    }


def _event_harvest_festival(ctx):
    if not ctx['users']:
        return None
    gift = random.randint(40, 65)
    for user in ctx['users']:
        _grant_nums(user, gift)
    return {
        'title': 'Праздник урожая',
        'tone': 'positive',
        'message': 'Праздник урожая: все участники получили по %s Нумов.' % gift,
        'payload': {'gift': gift, 'count': len(ctx['users'])},
    }


def _event_blessing(ctx):
    pool = [
        s for s in _unlocked_states(ctx['locked'], ctx['states'])
        if s.owner_clan_id and int(s.strength or 0) < TERRITORY_MAX_STRENGTH
    ]
    if len(pool) < 3:
        return None
    pct = 10
    affected = 0
    for state in pool:
        _, _, added = _raise_strength(state, pct=pct)
        if added:
            affected += 1
    if affected <= 0:
        return None
    return {
        'title': 'Благословение земель',
        'tone': 'positive',
        'message': 'Земли получили благословение: защита занятых областей окрепла на %s%%.' % pct,
        'payload': {'pct': pct, 'affected': affected},
    }


def _event_gold_rush(ctx):
    clans = [c for c in ctx['clans'] if _clan_members(c.id)]
    if not clans:
        return None
    clan = random.choice(clans)
    gift = random.randint(80, 120)
    members = _clan_members(clan.id)
    for user in members:
        _grant_nums(user, gift)
    return {
        'title': 'Золотая жила',
        'tone': 'positive',
        'message': 'На землях клана «%s» нашли золотую жилу: каждый участник получил %s Нумов.' % (clan.name, gift),
        'payload': {'clan_id': clan.id, 'gift': gift, 'members': len(members)},
    }


def _event_meteor(ctx):
    pool = _owned_with_strength(ctx['locked'], ctx['states'])
    if not pool:
        return None
    state = max(pool, key=lambda s: int(s.strength or 0))
    # Не всегда бьём самую сильную: иногда случайную крупную, чтобы не было предсказуемо.
    strong = sorted(pool, key=lambda s: int(s.strength or 0), reverse=True)[:5]
    state = random.choice(strong)
    pct = random.randint(32, 40)
    old, new_value, lost = _reduce_strength_pct(state, pct)
    if lost <= 0:
        return None
    region = _region_name(ctx['names'], state.region_index)
    clan = _clan_name(state.owner_clan_id)
    return {
        'title': 'Падение метеорита',
        'tone': 'negative',
        'message': 'Метеорит упал на %s: укрепления клана «%s» потеряли %s защиты.' % (region, clan, lost),
        'payload': {'region_index': state.region_index, 'from': old, 'to': new_value, 'pct': pct},
    }


def _event_war_drums(ctx):
    hours = 8
    return {
        'title': 'Боевые барабаны',
        'tone': 'mixed',
        'message': 'По всем землям бьют боевые барабаны: атаки сильнее на 10%% в течение %s часов.' % hours,
        'payload': {'hours': hours},
        'effects': [{'effect_type': 'all_attack_pct', 'value': 10.0, 'hours': hours}],
    }


def _event_long_night(ctx):
    hours = 8
    return {
        'title': 'Долгая ночь',
        'tone': 'negative',
        'message': 'Долгая ночь опустилась на карту: защита своих земель слабее на 10%% в течение %s часов.' % hours,
        'payload': {'hours': hours},
        'effects': [{'effect_type': 'all_defense_pct', 'value': -10.0, 'hours': hours}],
    }


def _event_trade_boom(ctx):
    hours = 8
    return {
        'title': 'Торговый бум',
        'tone': 'positive',
        'message': 'Торговый бум: награды Нумами за верные ответы выше на 15%% в течение %s часов.' % hours,
        'payload': {'hours': hours},
        'effects': [{'effect_type': 'all_nums_reward_pct', 'value': 15.0, 'hours': hours}],
    }


def _event_earthquake(ctx):
    pool = [s for s in _unlocked_states(ctx['locked'], ctx['states']) if int(s.strength or 0) > 0]
    chosen = _pick(pool, random.randint(4, 6))
    if len(chosen) < 3:
        return None
    pct = 20
    names = []
    details = []
    for state in chosen:
        old, new_value, lost = _reduce_strength_pct(state, pct)
        if lost <= 0:
            continue
        names.append(_region_name(ctx['names'], state.region_index))
        details.append({'region_index': state.region_index, 'from': old, 'to': new_value})
    if len(names) < 3:
        return None
    return {
        'title': 'Землетрясение',
        'tone': 'negative',
        'message': 'Землетрясение ударило по областям %s: защита этих земель упала на %s%%.' % (_join_ru(names), pct),
        'payload': {'pct': pct, 'regions': details},
    }


def _event_refugee_aid(ctx):
    poor = [u for u in ctx['users'] if int(u.nums_balance or 0) < 120]
    if len(poor) < 2:
        return None
    gift = 50
    for user in poor:
        _grant_nums(user, gift)
    return {
        'title': 'Обоз помощи',
        'tone': 'positive',
        'message': 'Обоз помощи раздал Нумы путникам с почти пустой казной: каждый получил %s Нумов.' % gift,
        'payload': {'gift': gift, 'count': len(poor)},
    }


def _event_border_fortify(ctx):
    owned_counts = {}
    for state in _unlocked_states(ctx['locked'], ctx['states']):
        if state.owner_clan_id:
            owned_counts[state.owner_clan_id] = owned_counts.get(state.owner_clan_id, 0) + 1
    weak_clans = [
        c for c in ctx['clans']
        if owned_counts.get(c.id, 0) > 0 and _clan_members(c.id)
    ]
    if not weak_clans:
        return None
    clan = min(weak_clans, key=lambda c: (owned_counts.get(c.id, 0), c.id))
    regions = [
        s for s in _unlocked_states(ctx['locked'], ctx['states'])
        if s.owner_clan_id == clan.id
    ]
    if not regions:
        return None
    hours = 8
    affected = 0
    for state in regions:
        if int(state.strength or 0) >= TERRITORY_MAX_STRENGTH:
            continue
        _, _, added = _raise_strength(state, pct=12)
        if added:
            affected += 1
    if affected:
        message = (
            'Клан «%s» собрал ополчение: защита его областей окрепла, '
            'а свои земли этот клан удерживает сильнее ещё %s часов.'
        ) % (clan.name, hours)
    else:
        message = (
            'Клан «%s» собрал ополчение: свои земли этот клан удерживает сильнее ещё %s часов.'
        ) % (clan.name, hours)
    return {
        'title': 'Сбор ополчения',
        'tone': 'positive',
        'message': message,
        'payload': {'clan_id': clan.id, 'affected': affected, 'hours': hours},
        'effects': [{
            'effect_type': 'clan_defense_pct',
            'target_clan_id': clan.id,
            'value': 12.0,
            'hours': hours,
        }],
    }


MINOR_EVENTS = [
    ('drought_local', _event_drought_local),
    ('raid_bandits', _event_raid_bandits),
    ('garrison_fatigue', _event_garrison_fatigue),
    ('pickpockets', _event_pickpockets),
    ('light_rain', _event_light_rain),
    ('good_hunt', _event_good_hunt),
    ('fog', _event_fog),
    ('tailwind', _event_tailwind),
    ('small_fire', _event_small_fire),
    ('found_cache', _event_found_cache),
    ('merchant_visit', _event_merchant_visit),
    ('wolves', _event_wolves),
    ('night_watch', _event_night_watch),
    ('wandering_healer', _event_wandering_healer),
]

MAJOR_EVENTS = [
    ('great_drought', _event_great_drought),
    ('barbarian_invasion', _event_barbarian_invasion),
    ('plague', _event_plague),
    ('royal_tax', _event_royal_tax),
    ('storm', _event_storm),
    ('harvest_festival', _event_harvest_festival),
    ('blessing', _event_blessing),
    ('gold_rush', _event_gold_rush),
    ('meteor', _event_meteor),
    ('war_drums', _event_war_drums),
    ('long_night', _event_long_night),
    ('trade_boom', _event_trade_boom),
    ('earthquake', _event_earthquake),
    ('refugee_aid', _event_refugee_aid),
    ('border_fortify', _event_border_fortify),
]


class _LazyUsers(list):
    """Список игроков подгружается только событиям, которым он нужен."""

    def __init__(self):
        super().__init__()
        self._loaded = False

    def _ensure(self):
        if not self._loaded:
            self.extend(_playable_users())
            self._loaded = True

    def __iter__(self):
        self._ensure()
        return super().__iter__()

    def __len__(self):
        self._ensure()
        return super().__len__()

    def __getitem__(self, item):
        self._ensure()
        return super().__getitem__(item)

    def __bool__(self):
        self._ensure()
        return super().__len__() > 0


def _build_context():
    locked, names, states = _region_maps()
    m = _models()
    return {
        'locked': locked,
        'names': names,
        'states': states,
        'users': _LazyUsers(),
        'clans': m.Clan.query.all(),
    }


def _quiet_event(severity):
    if severity == 'major':
        return {
            'title': 'Редкое затишье',
            'tone': 'mixed',
            'message': 'Даже в тревожный день дозоры не заметили большой беды. Земли на время затихли.',
            'payload': {'fallback': True},
        }
    return {
        'title': 'Спокойные часы',
        'tone': 'mixed',
        'message': 'На землях выдалось спокойное время. Дозоры не заметили ничего необычного.',
        'payload': {'fallback': True},
    }


def _choose_and_apply(severity):
    catalog = MAJOR_EVENTS if severity == 'major' else MINOR_EVENTS
    previous = _previous_event_type(severity)
    ordered = list(catalog)
    random.shuffle(ordered)
    if previous:
        ordered.sort(key=lambda item: 1 if item[0] == previous else 0)
    db = _db()
    for event_type, handler in ordered:
        # Savepoint: если событие не подошло, откатываем частичные изменения силы/баланса.
        nested = db.session.begin_nested()
        try:
            result = handler(_build_context())
            if result:
                nested.commit()
                result['event_type'] = event_type
                return result
            nested.rollback()
        except Exception:
            nested.rollback()
            raise
    fallback = _quiet_event(severity)
    fallback['event_type'] = 'quiet'
    return fallback


def _save_event(slot_key, severity, result, now):
    m = _models()
    db = _db()
    event = m.TerritoryWorldEvent(
        slot_key=slot_key,
        severity=severity,
        event_type=result.get('event_type') or 'quiet',
        tone=result.get('tone') or 'mixed',
        title=result.get('title') or 'Событие',
        message=result.get('message') or '',
        payload_json=json.dumps(result.get('payload') or {}, ensure_ascii=False),
        created_at=now,
    )
    db.session.add(event)
    db.session.flush()
    for effect in result.get('effects') or []:
        hours = float(effect.get('hours') or 0)
        if hours <= 0:
            continue
        db.session.add(m.TerritoryWorldEffect(
            event_id=event.id,
            effect_type=effect['effect_type'],
            target_region_index=effect.get('target_region_index'),
            target_clan_id=effect.get('target_clan_id'),
            value=float(effect.get('value') or 0),
            expires_at=now + timedelta(hours=hours),
        ))
    return event


def _slot_exists(slot_key):
    m = _models()
    return m.TerritoryWorldEvent.query.filter_by(slot_key=slot_key).first() is not None


def _generate_slot(slot_key, severity, now):
    db = _db()
    if _slot_exists(slot_key):
        return None
    result = _choose_and_apply(severity)
    try:
        event = _save_event(slot_key, severity, result, now)
        db.session.commit()
        return event
    except IntegrityError:
        db.session.rollback()
        return None
    except Exception:
        db.session.rollback()
        raise


def _prune_old_events():
    m = _models()
    db = _db()
    keep = (
        m.TerritoryWorldEvent.query
        .order_by(m.TerritoryWorldEvent.created_at.desc(), m.TerritoryWorldEvent.id.desc())
        .limit(KEEP_EVENTS)
        .all()
    )
    keep_ids = [row.id for row in keep]
    if keep_ids:
        old_events = m.TerritoryWorldEvent.query.filter(~m.TerritoryWorldEvent.id.in_(keep_ids)).all()
        old_ids = [row.id for row in old_events]
        if old_ids:
            m.TerritoryWorldEffect.query.filter(m.TerritoryWorldEffect.event_id.in_(old_ids)).delete(synchronize_session=False)
            m.TerritoryWorldEvent.query.filter(m.TerritoryWorldEvent.id.in_(old_ids)).delete(synchronize_session=False)
    cutoff = datetime.now() - timedelta(days=2)
    m.TerritoryWorldEffect.query.filter(m.TerritoryWorldEffect.expires_at < cutoff).delete(synchronize_session=False)
    db.session.commit()


def maybe_generate_world_events(now=None):
    """Создать недостающие события текущего слота. Безопасно вызывать часто."""
    m = _models()
    db = _db()
    now = now or datetime.now()
    capture_enabled, _, _ = m.get_territory_capture_settings()
    if not capture_enabled:
        return []
    created = []
    # Сначала мелкое окно, затем крупное событие дня: если оба выпали сразу,
    # в поле над картой останется более важное крупное сообщение.
    slots = [
        (current_minor_slot_key(now), 'minor'),
        (current_major_slot_key(now), 'major'),
    ]
    for slot_key, severity in slots:
        try:
            event = _generate_slot(slot_key, severity, now)
            if event is not None:
                created.append(event)
        except Exception:
            db.session.rollback()
            logger = getattr(m, 'logger', None)
            if logger:
                logger.exception('Не удалось создать мировое событие %s', slot_key)
    try:
        _prune_old_events()
    except Exception:
        db.session.rollback()
    return created


def serialize_event(event):
    if not event:
        return None
    payload = {}
    if event.payload_json:
        try:
            payload = json.loads(event.payload_json)
        except (TypeError, ValueError):
            payload = {}
    created = event.created_at or datetime.now()
    return {
        'id': event.id,
        'severity': event.severity,
        'event_type': event.event_type,
        'tone': event.tone,
        'title': event.title,
        'message': event.message,
        'payload': payload,
        'created_at': created.isoformat(),
        'created_at_display': created.strftime('%d.%m %H:%M'),
        'severity_label': 'Крупное' if event.severity == 'major' else 'Мелкое',
    }


def get_latest_event():
    m = _models()
    return (
        m.TerritoryWorldEvent.query
        .order_by(m.TerritoryWorldEvent.created_at.desc(), m.TerritoryWorldEvent.id.desc())
        .first()
    )


def get_recent_events(limit=HISTORY_LIMIT):
    m = _models()
    rows = (
        m.TerritoryWorldEvent.query
        .order_by(m.TerritoryWorldEvent.created_at.desc(), m.TerritoryWorldEvent.id.desc())
        .limit(max(1, int(limit)))
        .all()
    )
    return [serialize_event(row) for row in rows]


def get_active_effects(now=None):
    m = _models()
    now = now or datetime.now()
    return (
        m.TerritoryWorldEffect.query
        .filter(m.TerritoryWorldEffect.expires_at > now)
        .order_by(m.TerritoryWorldEffect.expires_at.asc())
        .all()
    )


def serialize_active_effects(now=None):
    now = now or datetime.now()
    locked, names, _states = _region_maps()
    items = []
    for effect in get_active_effects(now):
        items.append({
            'effect_type': effect.effect_type,
            'value': effect.value,
            'region_index': effect.target_region_index,
            'region_name': _region_name(names, effect.target_region_index) if effect.target_region_index is not None else None,
            'clan_id': effect.target_clan_id,
            'clan_name': _clan_name(effect.target_clan_id) if effect.target_clan_id else None,
            'expires_at': effect.expires_at.isoformat() if effect.expires_at else None,
            'expires_at_display': effect.expires_at.strftime('%d.%m %H:%M') if effect.expires_at else None,
        })
    return items


def apply_world_event_multipliers(clan_id, region_index, is_attack, damage_pct, defense_pct, xp_reward_pct, nums_reward_pct):
    """Добавить действующие мировые модификаторы к процентам удара."""
    now = datetime.now()
    world_attack = 0.0
    world_defense = 0.0
    world_nums = 0.0
    for effect in get_active_effects(now):
        et = effect.effect_type
        val = float(effect.value or 0)
        if et == 'all_attack_pct':
            world_attack += val
        elif et == 'all_defense_pct':
            world_defense += val
        elif et == 'all_nums_reward_pct':
            world_nums += val
        elif et == 'region_attack_pct' and region_index is not None and effect.target_region_index == region_index:
            world_attack += val
        elif et == 'region_defense_pct' and region_index is not None and effect.target_region_index == region_index:
            world_defense += val
        elif et == 'clan_attack_pct' and clan_id is not None and effect.target_clan_id == clan_id:
            world_attack += val
        elif et == 'clan_defense_pct' and clan_id is not None and effect.target_clan_id == clan_id:
            world_defense += val
    world_attack = max(WORLD_ATTACK_PCT_MIN, min(WORLD_ATTACK_PCT_MAX, world_attack))
    world_defense = max(WORLD_DEFENSE_PCT_MIN, min(WORLD_DEFENSE_PCT_MAX, world_defense))
    world_nums = max(WORLD_NUMS_PCT_MIN, min(WORLD_NUMS_PCT_MAX, world_nums))
    if is_attack:
        damage_pct += world_attack
    else:
        defense_pct += world_defense
    nums_reward_pct += world_nums
    return damage_pct, defense_pct, xp_reward_pct, nums_reward_pct


def collect_region_state_payload():
    m = _models()
    states = m.TerritoryRegionState.query.order_by(m.TerritoryRegionState.region_index).all()
    payload = {}
    for state in states:
        payload[str(state.region_index)] = {
            'owner_clan_id': state.owner_clan_id,
            'strength': int(state.strength or 0),
        }
    return payload
