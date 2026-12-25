# -*- coding: utf-8 -*-
"""Автоматические игроки битвы за территорию.

Четыре клана играют сами по себе и друг друга не координируют:
«Северный двор», «Тихая гавань», «Ржавый якорь» и «Ночной базар».
Урон и защита ботов на 80% слабее обычного игрока.
Внутри клана защитники держат свои области, атакующие бьют разные чужие земли,
сначала самые слабые. Часть нумов откладывают своему лидеру.
Если по их земле бьют, клан встаёт на оборону, а лидер покупает клановый щит
и проклятие на клан, который область забрал.

Запускаются вместе с сайтом (`python app.py`). Отдельно:

    python territory_bots.py
    python territory_bots.py --once --actions 2
    python territory_bots.py --correct-chance 0.7 --interval 20

Остановить — Ctrl+C в окне сервера. Энергия тратится по правилам игры и копится сама.
"""
import argparse
import json
import logging
import os
import random
import sys
import traceback
from datetime import datetime, timedelta

os.environ['VALERA_SKIP_SCHEDULER'] = '1'

from app import (  # noqa: E402
    CLAN_RANK_BARON,
    CLAN_RANK_COUNT,
    CLAN_RANK_DUKE,
    CLAN_RANK_KNIGHT,
    CLAN_RANK_MARQUIS,
    CLAN_RANK_VASSAL,
    SHOP_CATEGORY_CURSE,
    SHOP_CATEGORY_ENHANCEMENT,
    SHOP_CATEGORY_EQUIPMENT,
    SHOP_CONTEXT_TERRITORY,
    TERRITORY_STRUCTURE_BUILD_COST,
    TERRITORY_STRUCTURE_VILLAGE,
    ActiveItemBuff,
    Clan,
    ClanJoinRequest,
    ClanTerritoryMarker,
    ShopItem,
    TerritoryRegionConfig,
    TerritoryRegionState,
    TerritoryRegionStructure,
    TerritoryTask,
    User,
    UserEquipment,
    UserShopPurchase,
    _shop_item_effective_price,
    _territory_shop_buff_still_active,
    app,
    db,
    get_territory_capture_settings,
    get_territory_registration_enabled,
    grant_default_territory_shop_items,
    skill_points_total_for_level,
)

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

PEACE_ENERGY_RESERVE = 3
# Доля кругов, в которых бот отдаёт часть нумов лидеру. В тревоге отдают сразу.
TRIBUTE_CHANCE = 0.3
TRIBUTE_MIN = 250
# Лидер не тратит эти нумы на себя, пока нет нападения: хватает на клановое проклятие.
LEADER_WAR_CHEST = 5000
ROOT = os.path.dirname(os.path.abspath(__file__))


def bot(username, character_name, role, ability_class, skill_weights, clan_rank=None, leader=False):
    return {
        'username': username,
        'character_name': character_name,
        'role': role,
        'ability_class': ability_class,
        'skill_weights': skill_weights,
        'clan_rank': clan_rank,
        'leader': leader,
    }


# Кланы не делятся планами: у каждого свой состав, пароль и память карты.
# «Северный двор» пишет в старый файл, чтобы не забыть уже виденные удары.
CLANS = [
    {
        'name': 'Северный двор',
        'color': '#3d5a80',
        'password': 'dvor2019',
        'state_path': os.path.join(ROOT, 'territory_bots_state.json'),
        'roster': [
    {
        'username': 'severok',
        'character_name': 'Северок',
        'role': 'attack',
        'ability_class': 'warrior',
        'skill_weights': (0.58, 0.17, 0.25),
        'clan_rank': None,
        'leader': True,
    },
    {
        'username': 'morozko',
        'character_name': 'Морозко',
        'role': 'attack',
        'ability_class': 'warrior',
        'skill_weights': (0.68, 0.10, 0.22),
        'clan_rank': CLAN_RANK_DUKE,
        'leader': False,
    },
    {
        'username': 'karas',
        'character_name': 'Карась',
        'role': 'attack',
        'ability_class': 'tactician',
        'skill_weights': (0.50, 0.22, 0.28),
        'clan_rank': CLAN_RANK_COUNT,
        'leader': False,
    },
    {
        'username': 'belka',
        'character_name': 'Белка',
        'role': 'defense',
        'ability_class': 'guardian',
        'skill_weights': (0.12, 0.60, 0.28),
        'clan_rank': CLAN_RANK_MARQUIS,
        'leader': False,
    },
    {
        'username': 'kremen',
        'character_name': 'Кремень',
        'role': 'defense',
        'ability_class': 'guardian',
        'skill_weights': (0.10, 0.68, 0.22),
        'clan_rank': CLAN_RANK_BARON,
        'leader': False,
    },
    {
        'username': 'vyuga',
        'character_name': 'Вьюга',
        'role': 'attack',
        'ability_class': 'warrior',
        'skill_weights': (0.62, 0.14, 0.24),
        'clan_rank': CLAN_RANK_KNIGHT,
        'leader': False,
    },
    {
        'username': 'buran',
        'character_name': 'Буран',
        'role': 'attack',
        'ability_class': 'tactician',
        'skill_weights': (0.55, 0.18, 0.27),
        'clan_rank': CLAN_RANK_VASSAL,
        'leader': False,
    },
    {
        'username': 'tuman',
        'character_name': 'Туман',
        'role': 'defense',
        'ability_class': 'guardian',
        'skill_weights': (0.14, 0.62, 0.24),
        'clan_rank': CLAN_RANK_KNIGHT,
        'leader': False,
    },
    {
        'username': 'iskra',
        'character_name': 'Искра',
        'role': 'defense',
        'ability_class': 'sage',
        'skill_weights': (0.16, 0.52, 0.32),
        'clan_rank': CLAN_RANK_VASSAL,
        'leader': False,
    },
        ],
    },
    {
        'name': 'Тихая гавань',
        'color': '#1f6f6a',
        'password': 'gavan2019',
        'state_path': os.path.join(ROOT, 'territory_bots_state_gavan.json'),
        'roster': [
            bot('mayak', 'Маяк', 'attack', 'warrior', (0.60, 0.15, 0.25), leader=True),
            bot('shkval', 'Шквал', 'attack', 'tactician', (0.64, 0.12, 0.24), CLAN_RANK_DUKE),
            bot('shtil', 'Штиль', 'attack', 'warrior', (0.52, 0.20, 0.28), CLAN_RANK_BARON),
            bot('rif', 'Риф', 'defense', 'guardian', (0.12, 0.64, 0.24), CLAN_RANK_MARQUIS),
            bot('chaika', 'Чайка', 'defense', 'sage', (0.16, 0.50, 0.34), CLAN_RANK_COUNT),
            bot('briz', 'Бриз', 'attack', 'warrior', (0.58, 0.16, 0.26), CLAN_RANK_KNIGHT),
            bot('parus', 'Парус', 'attack', 'tactician', (0.55, 0.18, 0.27), CLAN_RANK_VASSAL),
            bot('buhta', 'Бухта', 'defense', 'guardian', (0.14, 0.62, 0.24), CLAN_RANK_KNIGHT),
            bot('volna', 'Волна', 'defense', 'sage', (0.18, 0.46, 0.36), CLAN_RANK_VASSAL),
        ],
    },
    {
        'name': 'Ржавый якорь',
        'color': '#8a4b2f',
        'password': 'yakor2019',
        'state_path': os.path.join(ROOT, 'territory_bots_state_yakor.json'),
        'roster': [
            bot('yakor', 'Якорь', 'attack', 'warrior', (0.66, 0.12, 0.22), leader=True),
            bot('kryuk', 'Крюк', 'attack', 'tactician', (0.54, 0.20, 0.26), CLAN_RANK_DUKE),
            bot('kompas', 'Компас', 'attack', 'sage', (0.48, 0.18, 0.34), CLAN_RANK_BARON),
            bot('bochka', 'Бочка', 'defense', 'guardian', (0.10, 0.68, 0.22), CLAN_RANK_MARQUIS),
            bot('smola', 'Смола', 'defense', 'guardian', (0.14, 0.60, 0.26), CLAN_RANK_COUNT),
            bot('kil', 'Киль', 'attack', 'warrior', (0.62, 0.14, 0.24), CLAN_RANK_KNIGHT),
            bot('tros', 'Трос', 'attack', 'tactician', (0.52, 0.22, 0.26), CLAN_RANK_VASSAL),
            bot('trum', 'Трюм', 'defense', 'guardian', (0.11, 0.64, 0.25), CLAN_RANK_KNIGHT),
            bot('rul', 'Руль', 'defense', 'sage', (0.15, 0.50, 0.35), CLAN_RANK_VASSAL),
        ],
    },
    {
        'name': 'Ночной базар',
        'color': '#5c3d8a',
        'password': 'bazar2019',
        'state_path': os.path.join(ROOT, 'territory_bots_state_bazar.json'),
        'roster': [
            bot('baryga', 'Барыга', 'attack', 'tactician', (0.56, 0.16, 0.28), leader=True),
            bot('fishka', 'Фишка', 'attack', 'warrior', (0.66, 0.12, 0.22), CLAN_RANK_DUKE),
            bot('kozyr', 'Козырь', 'attack', 'warrior', (0.50, 0.22, 0.28), CLAN_RANK_BARON),
            bot('ten', 'Тень', 'defense', 'guardian', (0.12, 0.66, 0.22), CLAN_RANK_MARQUIS),
            bot('moneta', 'Монета', 'defense', 'sage', (0.18, 0.48, 0.34), CLAN_RANK_COUNT),
            bot('lot', 'Лот', 'attack', 'warrior', (0.60, 0.15, 0.25), CLAN_RANK_KNIGHT),
            bot('kurs', 'Курс', 'attack', 'tactician', (0.54, 0.18, 0.28), CLAN_RANK_VASSAL),
            bot('sklad', 'Склад', 'defense', 'guardian', (0.13, 0.63, 0.24), CLAN_RANK_KNIGHT),
            bot('stavka', 'Ставка', 'defense', 'sage', (0.17, 0.47, 0.36), CLAN_RANK_VASSAL),
        ],
    },
]

CLASS_TITLE = {
    'warrior': 'воин',
    'guardian': 'страж',
    'tactician': 'тактик',
    'sage': 'мудрец',
}
RANK_LADDER = [
    CLAN_RANK_VASSAL,
    CLAN_RANK_KNIGHT,
    CLAN_RANK_BARON,
    CLAN_RANK_COUNT,
    CLAN_RANK_MARQUIS,
    CLAN_RANK_DUKE,
]
EQUIP_SLOTS = ('helmet', 'chest', 'pants', 'gloves', 'boots', 'weapon_main', 'weapon_off')


def log(message):
    text = f'[{datetime.now():%H:%M:%S}] {message}'
    print(text, flush=True)
    logging.getLogger('territory_bots').info(text)


def with_db(fn):
    with app.app_context():
        try:
            return fn()
        finally:
            db.session.remove()


def rank_at_least(current, desired):
    if not desired:
        return True
    current_idx = RANK_LADDER.index(current) if current in RANK_LADDER else -1
    return current_idx >= RANK_LADDER.index(desired)


def distribute_points(current, total, weights):
    """Добавить свободные очки к текущим навыкам, не уменьшая уже вложенные."""
    current = [int(x) for x in current]
    free = int(total) - sum(current)
    if free <= 0:
        return current
    result = current[:]
    weight_sum = sum(weights) or 1
    for _ in range(free):
        spent_next = sum(result) + 1
        best_i = 0
        best_deficit = -1e9
        for i, weight in enumerate(weights):
            deficit = spent_next * (weight / weight_sum) - result[i]
            if deficit > best_deficit:
                best_deficit = deficit
                best_i = i
        result[best_i] += 1
    return result


class Player:
    def __init__(self, spec, password):
        self.spec = spec
        self.username = spec['username']
        self.name = spec['character_name']
        self.password = password
        self.client = app.test_client()

    def login(self):
        response = self.client.post('/login', data={
            'username': self.username,
            'password': self.password,
        }, follow_redirects=False)
        return response.status_code in (302, 303)

    def call(self, method, path, **kwargs):
        response = getattr(self.client, method)(path, **kwargs)
        location = response.headers.get('Location') or ''
        if response.status_code in (301, 302) and '/login' in location:
            if self.login():
                response = getattr(self.client, method)(path, **kwargs)
        data = response.get_json(silent=True)
        return response.status_code, data


def load_user(username):
    def read():
        user = User.query.filter_by(username=username).first()
        if not user:
            return None
        user.ensure_energy_refill()
        db.session.commit()
        return {
            'id': user.id,
            'name': user.character_name or user.username,
            'level': user.level or 1,
            'energy': int(user.current_energy_value),
            'energy_max': int(user.energy),
            'damage_skill': user.damage_skill or 0,
            'defense_skill': user.defense_skill or 0,
            'energy_skill': user.energy_skill or 0,
            'skill_cap': skill_points_total_for_level(user.level or 1),
            'nums': user.nums_balance or 0,
            'clan_id': user.clan_id,
            'clan_rank': user.clan_rank,
            'ability_class': user.ability_class,
            'damage': int(user.damage),
            'defense': int(user.defense),
        }
    return with_db(read)


def user_exists(username):
    return with_db(lambda: User.query.filter_by(username=username).first() is not None)


def create_user_direct(spec, password):
    def write():
        if User.query.filter_by(username=spec['username']).first():
            return
        user = User(username=spec['username'], character_name=spec['character_name'])
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        grant_default_territory_shop_items(user)
        db.session.commit()
    with_db(write)


def ensure_player(spec, password):
    player = Player(spec, password)
    if not user_exists(spec['username']):
        response = player.client.post('/register', data={
            'username': spec['username'],
            'password': password,
            'password_confirm': password,
            'character_name': spec['character_name'],
        }, follow_redirects=False)
        if response.status_code not in (302, 303) or not user_exists(spec['username']):
            create_user_direct(spec, password)
            if not player.login():
                raise SystemExit(f'Не удалось создать игрока {spec["character_name"]}')
        log(f'{spec["character_name"]} зарегистрировался')
    elif not player.login():
        raise SystemExit(
            f'Логин {spec["username"]} уже занят, но пароль клана не подходит. '
            f'Этот человек уже есть в игре — скрипт его не трогает.'
        )
    return player


def ensure_clan(players, name, color):
    leader = players[0]

    def find():
        user = User.query.filter_by(username=leader.username).first()
        clan = Clan.query.get(user.clan_id) if user and user.clan_id else None
        if clan is None:
            clan = Clan.query.filter_by(name=name).first()
        if clan is None:
            return {'leader_id': user.id if user else None}
        return {
            'id': clan.id,
            'name': clan.name,
            'owner_id': clan.owner_id,
            'leader_id': user.id if user else None,
            'leader_in': bool(user and user.clan_id == clan.id),
        }

    info = with_db(find)
    if 'id' not in info:
        code, data = leader.call('post', '/api/clan/create', data={
            'name': name,
            'color': color,
        })
        if not data or not data.get('success'):
            error = (data or {}).get('error') or f'код {code}'
            raise SystemExit(f'Не удалось создать клан «{name}»: {error}')
        info = {
            'id': data['clan']['id'],
            'name': name,
            'owner_id': info['leader_id'],
            'leader_id': info['leader_id'],
            'leader_in': True,
        }
        log(f'{leader.name} основал клан «{name}»')
    elif not info['leader_in']:
        if info['owner_id'] != info['leader_id']:
            raise SystemExit(
                f'Клан «{info["name"]}» уже есть, но {leader.name} в нём не состоит. '
                f'Скрипт не забирает чужой клан.'
            )
    elif info['name'] != name:
        log(f'{leader.name} уже в клане «{info["name"]}» — играем им')

    clan_id = info['id']
    for player in players[1:]:
        user = load_user(player.username)
        if user['clan_id'] == clan_id:
            continue
        if user['clan_id']:
            log(f'{player.name} уже в другом клане, не трогаю')
            continue
        player.call('post', '/api/clan/join-request', json={
            'clan_id': clan_id,
            'message': 'Возьмите в отряд',
        })

    def pending_ids():
        rows = ClanJoinRequest.query.filter_by(clan_id=clan_id, status='pending').all()
        return [row.id for row in rows]

    for request_id in with_db(pending_ids):
        leader.call('post', f'/api/clan/{clan_id}/accept/{request_id}')

    for player in players[1:]:
        user = load_user(player.username)
        desired = player.spec['clan_rank']
        if user['clan_id'] != clan_id or rank_at_least(user['clan_rank'], desired):
            continue
        code, data = leader.call(
            'post',
            f'/api/clan/{clan_id}/rank/{user["id"]}',
            json={'rank': desired},
        )
        if data and data.get('success'):
            log(f'{player.name}: звание обновлено')
        else:
            log(f'{player.name}: не удалось выдать звание ({(data or {}).get("error") or code})')
    return clan_id


def load_map():
    def read():
        configs = TerritoryRegionConfig.query.order_by(TerritoryRegionConfig.region_index).all()
        states = {row.region_index: row for row in TerritoryRegionState.query.all()}
        structures = {
            row.region_index: row.structure_type
            for row in TerritoryRegionStructure.query.all()
        }
        regions = []
        for config in configs:
            state = states.get(config.region_index)
            regions.append({
                'index': config.region_index,
                'name': config.display_name or f'Область {config.region_index + 1}',
                'locked': bool(config.is_locked),
                'owner': state.owner_clan_id if state else None,
                'strength': int(state.strength or 0) if state else 0,
            })
        return regions, structures
    return with_db(read)


def battle_is_open():
    def read():
        registration = get_territory_registration_enabled()
        capture, _start, _end = get_territory_capture_settings()
        return bool(registration), bool(capture)
    return with_db(read)


class MapWatch:
    """Помнит прочность областей и замечает чужие удары между обходами."""

    def __init__(self, state_path):
        self.state_path = state_path
        self.memory = {}
        self.threats = {}
        self.clan_id = None
        self.greeted = False

    def load(self, clan_id):
        self.clan_id = clan_id
        if not os.path.exists(self.state_path):
            return
        try:
            with open(self.state_path, 'r', encoding='utf-8') as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return
        if data.get('clan_id') != clan_id:
            return
        self.greeted = bool(data.get('greeted'))
        self.memory = {
            int(key): (value[0], int(value[1]))
            for key, value in (data.get('memory') or {}).items()
        }
        self.threats = {int(key): value for key, value in (data.get('threats') or {}).items()}

    def save(self):
        payload = {
            'clan_id': self.clan_id,
            'greeted': self.greeted,
            'memory': {str(key): [owner, strength] for key, (owner, strength) in self.memory.items()},
            'threats': {str(key): value for key, value in self.threats.items()},
        }
        with open(self.state_path, 'w', encoding='utf-8') as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

    def observe(self, clan_id, regions):
        news = []
        cleared = []
        threats = dict(self.threats)
        for region in regions:
            if region['locked']:
                continue
            index = region['index']
            owner = region['owner']
            strength = region['strength']
            name = region['name']
            previous = self.memory.get(index)
            self.memory[index] = (owner, strength)
            if previous is None:
                continue
            prev_owner, prev_strength = previous
            threat = threats.get(index)

            if prev_owner == clan_id and owner != clan_id:
                threats[index] = {
                    'kind': 'lost',
                    'baseline': prev_strength,
                    'drop': prev_strength,
                    'name': name,
                }
                if not threat or threat.get('kind') != 'lost':
                    news.append(f'«{name}» потеряна (была прочность {prev_strength})')
                continue

            if prev_owner == clan_id and owner == clan_id and strength < prev_strength:
                drop = prev_strength - strength
                if threat and threat.get('kind') == 'damaged':
                    threat['drop'] = int(threat.get('drop') or 0) + drop
                    threat['name'] = name
                else:
                    threats[index] = {
                        'kind': 'damaged',
                        'baseline': prev_strength,
                        'drop': drop,
                        'name': name,
                    }
                    news.append(f'«{name}» атакуют: прочность {prev_strength} → {strength}')
                continue

            if not threat:
                continue
            if threat.get('kind') == 'lost' and owner == clan_id and strength > 0:
                threats.pop(index, None)
                cleared.append(f'«{name}» отбили')
            elif threat.get('kind') == 'damaged' and owner == clan_id and strength >= int(threat.get('baseline') or 0):
                threats.pop(index, None)
                cleared.append(f'«{name}» удержана, прочность {strength}')
            elif threat.get('kind') == 'damaged' and owner != clan_id:
                threats[index] = {
                    'kind': 'lost',
                    'baseline': int(threat.get('baseline') or prev_strength),
                    'drop': int(threat.get('baseline') or prev_strength),
                    'name': name,
                }
                news.append(f'«{name}» забрали, пока держали оборону')

        self.threats = threats
        return news, cleared


def assign(jobs, players, regions, action, pile):
    if not players or not regions:
        return
    if pile:
        for player in players:
            jobs[player.username] = (action, regions[0])
        return
    for index, player in enumerate(players):
        jobs[player.username] = (action, regions[index % len(regions)])


def plan_round(players, regions, threats, clan_id):
    """Защитники держат свои земли, атакующие расходятся по чужим.

    Чужие области идут от самой слабой. Нейтральные — следом, если чужих
    меньше, чем атакующих. На одну область толпятся только когда целей меньше,
    чем людей, или когда под ударом одна конкретная область.
    """
    open_regions = [region for region in regions if not region['locked']]
    by_index = {region['index']: region for region in open_regions}
    attackers = [player for player in players if player.spec['role'] == 'attack']
    defenders = [player for player in players if player.spec['role'] == 'defense']
    jobs = {}

    def by_strength(region):
        return (region['strength'], region['index'])

    own = sorted(
        [region for region in open_regions if region['owner'] == clan_id],
        key=by_strength,
    )
    neutral = sorted(
        [region for region in open_regions if region['owner'] is None],
        key=by_strength,
    )
    enemy = sorted(
        [region for region in open_regions if region['owner'] not in (None, clan_id)],
        key=by_strength,
    )
    # Сначала наименее защищённые чужие, потом нейтральные.
    hunt = enemy + neutral

    if threats:
        lost = sorted(
            [by_index[index] for index, info in threats.items() if info.get('kind') == 'lost' and index in by_index],
            key=by_strength,
        )
        damaged_ids = {
            index for index, info in threats.items()
            if info.get('kind') == 'damaged' and index in by_index
        }
        damaged = [region for region in own if region['index'] in damaged_ids]
        if lost and damaged:
            assign(jobs, attackers, lost, 'retake', pile=len(lost) == 1)
            assign(jobs, defenders, damaged, 'defend', pile=len(damaged) == 1)
        elif lost:
            assign(jobs, attackers, lost, 'retake', pile=len(lost) == 1)
            if own:
                assign(jobs, defenders, own, 'defend', pile=len(own) == 1)
            else:
                assign(jobs, defenders, lost, 'retake', pile=len(lost) == 1)
        elif damaged:
            assign(jobs, defenders, damaged, 'defend', pile=len(damaged) == 1)
            assign(jobs, attackers, damaged, 'defend', pile=len(damaged) == 1)
        return jobs

    if own:
        assign(jobs, defenders, own, 'defend', pile=False)
    elif hunt:
        # Следующие по слабости, чтобы не вставать туда же, куда уже идут атакующие.
        offset = min(len(attackers), len(hunt))
        assign(jobs, defenders, hunt[offset:] or hunt, 'capture', pile=False)

    if hunt:
        assign(jobs, attackers, hunt, 'capture', pile=False)
    elif own:
        assign(jobs, attackers, own, 'defend', pile=False)
    return jobs


def describe_plan(jobs, alert, players):
    if not jobs:
        return 'На карте нет открытых областей'
    names = {player.username: player.name for player in players}
    bits = []
    for username, (action, region) in jobs.items():
        player = {'character_name': names.get(username, username)}
        if action == 'defend':
            verb = 'держит'
        elif action == 'retake':
            verb = 'отбивает'
        elif region['owner'] is None:
            verb = 'берёт нейтральную'
        else:
            verb = 'штурмует'
        bits.append(f'{player["character_name"]} {verb} «{region["name"]}» ({region["strength"]})')
    prefix = 'Тревога' if alert else 'Спокойно'
    return prefix + '. ' + '; '.join(bits)


def accuracy_for(spec, alert, base):
    chance = base
    if spec['role'] == 'defense':
        chance += 0.08
    if alert:
        chance += 0.12
    return min(0.95, chance)


def correct_answer(task_id):
    def read():
        task = TerritoryTask.query.get(task_id)
        return task.correct_answer if task else None
    return with_db(read)


def spend_skills(player, user):
    weights = player.spec['skill_weights']
    desired = distribute_points(
        [user['damage_skill'], user['defense_skill'], user['energy_skill']],
        user['skill_cap'],
        weights,
    )
    if desired == [user['damage_skill'], user['defense_skill'], user['energy_skill']]:
        return
    code, data = player.call('post', '/api/cabinet/skills', json={
        'damage_skill': desired[0],
        'defense_skill': desired[1],
        'energy_skill': desired[2],
    })
    if data and data.get('success'):
        log(
            f'{player.name} распределил навыки: атака {desired[0]}, '
            f'защита {desired[1]}, энергия {desired[2]}'
        )
    else:
        log(f'{player.name}: навыки не сохранились ({(data or {}).get("error") or code})')


def spend_abilities(player):
    code, data = player.call('get', '/api/cabinet/abilities')
    if not data or not data.get('success'):
        return
    if not data.get('class_chosen'):
        code, chosen = player.call('post', '/api/cabinet/abilities/choose-class', json={
            'branch_id': player.spec['ability_class'],
        })
        if not chosen or not chosen.get('success'):
            log(f'{player.name}: класс не выбран ({(chosen or {}).get("error") or code})')
            return
        title = CLASS_TITLE.get(player.spec['ability_class'], player.spec['ability_class'])
        log(f'{player.name} выбрал путь: {title}')
        data = chosen
    for _ in range(8):
        options = [item for item in data.get('abilities') or [] if item.get('can_upgrade')]
        if not options:
            return
        options.sort(key=lambda item: (item.get('tier') or 1, item.get('cost_per_rank') or 1, item.get('code') or ''))
        code, data = player.call('post', '/api/cabinet/abilities/upgrade', json={
            'ability_code': options[0]['code'],
        })
        if not data or not data.get('success'):
            return
        log(f'{player.name} прокачал умение «{options[0].get("name") or options[0]["code"]}»')


def effect_rows(item):
    return [
        (effect.effect_type, float(effect.percent_change or 0), effect.target or 'self')
        for effect in item.effects
    ]


def catalog(level):
    def read():
        items = ShopItem.query.filter_by(shop_context=SHOP_CONTEXT_TERRITORY).all()
        rows = []
        for item in items:
            if item.category not in (SHOP_CATEGORY_ENHANCEMENT, SHOP_CATEGORY_CURSE, SHOP_CATEGORY_EQUIPMENT):
                continue
            rows.append({
                'id': item.id,
                'name': item.name,
                'category': item.category,
                'price': int(_shop_item_effective_price(item, level) or 0),
                'slot': (item.equipment_slot or '').strip().lower(),
                'effects': effect_rows(item),
            })
        return rows
    return with_db(read)


def stat_score(item, effect_type, target):
    effects = item['effects']
    if not effects:
        return 0
    if target is not None and any(effect_target != target for _kind, _pct, effect_target in effects):
        return 0
    return sum(pct for kind, pct, _target in effects if kind == effect_type and pct > 0)


def buff_is_active(user_id, clan_id, region_index, effect_type, target, category):
    def read():
        now = datetime.now()
        query = ActiveItemBuff.query
        if target == 'self':
            query = query.filter_by(user_id=user_id)
        elif target == 'clan':
            query = query.filter_by(clan_id=clan_id)
        else:
            query = query.filter_by(region_index=region_index)
        for buff in query.all():
            if not _territory_shop_buff_still_active(buff, now):
                continue
            item = buff.shop_item
            if not item or item.category != category:
                continue
            for effect in item.effects:
                effect_target = effect.target or 'self'
                if effect_target == target and effect.effect_type == effect_type and (effect.percent_change or 0) > 0:
                    return True
        return False
    return with_db(read)


def owned_consumable(user_id, effect_type, target, category):
    def read():
        best = None
        purchases = UserShopPurchase.query.filter_by(user_id=user_id).all()
        for purchase in purchases:
            item = purchase.shop_item
            if not item or item.category != category:
                continue
            effects = effect_rows(item)
            if any(effect_target != target for _kind, _pct, effect_target in effects):
                continue
            score = sum(pct for kind, pct, _target in effects if kind == effect_type and pct > 0)
            if score <= 0:
                continue
            if best is None or score > best[0]:
                best = (score, purchase.id, item.name)
        return None if best is None else {'purchase_id': best[1], 'name': best[2]}
    return with_db(read)


def use_item(player, purchase_id, target, region_index, clan_id):
    payload = {}
    if target == 'region':
        payload['region_index'] = region_index
    elif target == 'clan':
        payload['clan_id'] = clan_id
    _code, data = player.call('post', f'/api/cabinet/inventory/{purchase_id}/use', json=payload)
    return bool(data and data.get('success')), (data or {}).get('error')


def buy_item(player, item_id):
    _code, data = player.call('post', '/api/shop/purchase', json={'item_id': item_id})
    if not data or not data.get('success'):
        return None, (data or {}).get('error')
    return data.get('purchase_id'), None


def ensure_consumable(player, user, items, effect_type, target, region_index, clan_id, budget, category=SHOP_CATEGORY_ENHANCEMENT, note=''):
    if buff_is_active(user['id'], clan_id, region_index, effect_type, target, category):
        return False
    owned = owned_consumable(user['id'], effect_type, target, category)
    if owned:
        ok, error = use_item(player, owned['purchase_id'], target, region_index, clan_id)
        if ok:
            log(f'{player.name} использовал «{owned["name"]}»{(" " + note) if note else ""}')
            return True
        log(f'{player.name} не смог использовать «{owned["name"]}»: {error}')
        return False
    candidates = []
    for item in items:
        if item['category'] != category or item['price'] <= 0 or item['price'] > budget:
            continue
        score = stat_score(item, effect_type, target)
        if score <= 0:
            continue
        candidates.append((score / item['price'], -item['price'], item))
    if not candidates:
        return False
    _value, _price, item = max(candidates)
    purchase_id, error = buy_item(player, item['id'])
    if not purchase_id:
        log(f'{player.name} не купил «{item["name"]}»: {error}')
        return False
    ok, error = use_item(player, purchase_id, target, region_index, clan_id)
    if ok:
        log(f'{player.name} купил и применил «{item["name"]}» за {item["price"]} нумов{(" " + note) if note else ""}')
        return True
    log(f'{player.name} купил «{item["name"]}», но не применил: {error}')
    return False


def filled_slots(user_id):
    def read():
        return {row.slot for row in UserEquipment.query.filter_by(user_id=user_id).all()}
    return with_db(read)


def slot_for_item(item_slot, filled):
    if item_slot == 'weapon':
        if 'weapon_main' not in filled:
            return 'weapon_main'
        if 'weapon_off' not in filled:
            return 'weapon_off'
        return None
    if item_slot in EQUIP_SLOTS and item_slot not in filled:
        return item_slot
    return None


def buy_gear(player, user, items, budget):
    if budget <= 0:
        return
    filled = filled_slots(user['id'])
    if set(EQUIP_SLOTS).issubset(filled):
        return
    want = 'defense' if player.spec['role'] == 'defense' else 'damage'
    best = None
    for item in items:
        if item['category'] != SHOP_CATEGORY_EQUIPMENT or item['price'] <= 0 or item['price'] > budget:
            continue
        slot = slot_for_item(item['slot'], filled)
        if not slot:
            continue
        score = stat_score(item, want, target=None)
        if score <= 0:
            continue
        value = score / item['price']
        if best is None or value > best[0]:
            best = (value, item, slot)
    if best is None:
        return
    _value, item, slot = best
    purchase_id, error = buy_item(player, item['id'])
    if not purchase_id:
        log(f'{player.name} не купил снаряжение «{item["name"]}»: {error}')
        return
    _code, data = player.call('post', '/api/cabinet/equipment/equip', json={
        'purchase_id': purchase_id,
        'slot': slot,
    })
    if data and data.get('success'):
        log(f'{player.name} надел «{item["name"]}» ({slot}) за {item["price"]} нумов')
    else:
        log(f'{player.name} купил «{item["name"]}», но не надел ({(data or {}).get("error")})')


def spendable(nums, alert, leader, has_structure):
    reserve = 150 if alert else 700
    if leader and not alert:
        reserve = max(reserve, LEADER_WAR_CHEST)
        if not has_structure:
            reserve += TERRITORY_STRUCTURE_BUILD_COST[TERRITORY_STRUCTURE_VILLAGE]
    return max(0, nums - reserve)


def maybe_tribute(player, user, leader, alert):
    """Часть свободных нумов уходит лидеру, не каждый круг."""
    if player.spec['leader']:
        return
    if random.random() > (1.0 if alert else TRIBUTE_CHANCE):
        return
    keep = 400 if alert else 900
    surplus = int(user['nums'] or 0) - keep
    if surplus < TRIBUTE_MIN:
        return
    amount = int(surplus * (0.55 if alert else 0.35))
    if amount < TRIBUTE_MIN:
        return
    _code, data = player.call('post', '/api/nums/transfer', json={
        'username': leader.username,
        'amount': amount,
    })
    if data and data.get('success'):
        log(f'{player.name} перевёл {leader.name} {amount} нумов в казну')
    else:
        error = (data or {}).get('error') or 'перевод не прошёл'
        log(f'{player.name} не перевёл нумы: {error}')


def clan_label(clan_id):
    def read():
        clan = Clan.query.get(clan_id)
        return clan.name if clan else 'чужой клан'
    return with_db(read)


def curse_attackers(player, user, items, clan_id, threats, regions):
    """Проклятие на клан, который забрал нашу область, и усиление атаки своим."""
    by_index = {region['index']: region for region in regions}
    enemies = []
    for index, info in threats.items():
        if info.get('kind') != 'lost':
            continue
        region = by_index.get(int(index))
        owner = region['owner'] if region else None
        if not owner or owner == clan_id or any(owner == known for known, _name in enemies):
            continue
        enemies.append((owner, region['name']))
    for enemy_id, region_name in enemies[:2]:
        budget = spendable(user['nums'], True, True, True)
        note = f'на клан «{clan_label(enemy_id)}», который забрал «{region_name}»'
        for effect in ('defense', 'damage'):
            if ensure_consumable(
                player, user, items, effect, 'clan',
                0, enemy_id, budget,
                category=SHOP_CATEGORY_CURSE,
                note=note,
            ):
                user = load_user(player.username) or user
                break
    budget = spendable(user['nums'], True, True, True)
    if ensure_consumable(
        player, user, items, 'damage', 'clan',
        0, clan_id, budget,
    ):
        user = load_user(player.username) or user
    return user


def prepare_for_fight(player, user, job, alert, clan_id, items, allow_region_buff, has_structure):
    action, region = job
    want = 'defense' if action == 'defend' else 'damage'
    if alert and user['energy'] < 4:
        if ensure_consumable(
            player, user, items, 'current_energy', 'self',
            region['index'], clan_id, user['nums'],
        ):
            user = load_user(player.username) or user
    budget = spendable(user['nums'], alert, player.spec['leader'], has_structure)
    if ensure_consumable(
        player, user, items, want, 'self',
        region['index'], clan_id, budget,
    ):
        user = load_user(player.username) or user
        budget = spendable(user['nums'], alert, player.spec['leader'], has_structure)
    if player.spec['leader'] and alert:
        if ensure_consumable(
            player, user, items, 'defense', 'clan',
            region['index'], clan_id, budget,
        ):
            user = load_user(player.username) or user
            budget = spendable(user['nums'], alert, player.spec['leader'], has_structure)
    if allow_region_buff and alert:
        ensure_consumable(
            player, user, items, want, 'region',
            region['index'], clan_id, budget,
        )
        user = load_user(player.username) or user
    return user


def do_task(player, region, chance):
    _code, data = player.call('get', f'/api/territory-battle/task?region_index={region["index"]}')
    if not data or not data.get('success'):
        return 'stop', (data or {}).get('error') or 'задача не выдана'
    task = data.get('task') or {}
    task_id = task.get('id')
    right = correct_answer(task_id) if task_id else None
    answer = right if right is not None and random.random() < chance else '0'
    _code, result = player.call('post', '/api/territory-battle/apply-action', json={
        'region_index': region['index'],
        'task_id': task_id,
        'answer': answer,
    })
    if not result or not result.get('success'):
        return 'stop', (result or {}).get('error') or 'ход не принят'
    return 'ok', result


def play_tasks(player, user, job, alert, base_chance, action_limit):
    action, region = job
    chance = accuracy_for(player.spec, alert, base_chance)
    reserve = 0 if alert else PEACE_ENERGY_RESERVE
    energy = user['energy']
    done = 0
    leveled = False
    while energy > reserve and (not action_limit or done < action_limit):
        status, result = do_task(player, region, chance)
        if status != 'ok':
            if result and 'энерг' not in str(result).lower():
                log(f'{player.name} остановился на «{region["name"]}»: {result}')
            break
        done += 1
        energy = int(result.get('current_energy') if result.get('current_energy') is not None else energy - 1)
        leveled = leveled or bool(result.get('leveled_up'))
        if result.get('correct'):
            log(
                f'{player.name} верно, «{region["name"]}»: '
                f'+{result.get("xp_gained") or 0} опыта, +{result.get("nums_gained") or 0} нумов, '
                f'прочность {result.get("strength")}, энергия {energy}'
            )
        else:
            log(f'{player.name} ошибся на «{region["name"]}», энергия {energy}')
    return done, leveled


def attack_demogorgon(player, user, base_chance, reserve):
    """Бьёт армию, пока она жива и у бота есть энергия сверх запаса."""
    energy = int(user.get('energy') or 0)
    did = False
    while energy > reserve:
        _code, data = player.call('post', '/api/territory/demogorgons/task')
        if not data or not data.get('success'):
            break
        if data.get('current_energy') is not None:
            energy = int(data.get('current_energy'))
        else:
            energy -= 1
        task_id = (data.get('task') or {}).get('id')
        right = correct_answer(task_id) if task_id else None
        answer = right if right is not None and random.random() < accuracy_for(player.spec, False, base_chance) else '0'
        _code, result = player.call('post', '/api/territory/demogorgons/answer', json={
            'task_id': task_id,
            'answer': answer,
        })
        if not result or not result.get('success'):
            break
        did = True
        if result.get('correct'):
            log(f'{player.name} ударил армию Демогоргонов на {result.get("damage_done") or 0}')
        else:
            log(f'{player.name} промахнулся по армии Демогоргонов')
        health = result.get('army_health')
        if health is not None and int(health) <= 0:
            log(f'{player.name} добил армию Демогоргонов')
            break
    return did


def current_marker(clan_id):
    def read():
        marker = ClanTerritoryMarker.query.filter_by(clan_id=clan_id).first()
        if not marker:
            return None
        return marker.region_index, marker.marker_type
    return with_db(read)


def update_marker(leader, clan_id, jobs):
    if not jobs:
        return
    counts = {}
    regions = {}
    for action, region in jobs.values():
        counts[region['index']] = counts.get(region['index'], 0) + (2 if action in ('defend', 'retake') else 1)
        regions[region['index']] = region
    index = max(counts, key=counts.get)
    region = regions[index]
    kind = 'defend' if region['owner'] == clan_id else 'attack'
    if current_marker(clan_id) == (index, kind):
        return
    _code, data = leader.call('post', '/api/territory-battle/clan-marker', json={
        'region_index': index,
        'marker_type': kind,
    })
    if data and data.get('success'):
        title = 'защита' if kind == 'defend' else 'нападение'
        log(f'{leader.name} поставил метку «{title}» на «{region["name"]}»')


def maybe_build(leader, clan_id, regions, structures, threats, nums):
    if threats:
        return
    cost = TERRITORY_STRUCTURE_BUILD_COST[TERRITORY_STRUCTURE_VILLAGE]
    if nums < cost:
        return
    own = [
        region for region in regions
        if region['owner'] == clan_id
        and not region['locked']
        and region['index'] not in structures
        and region['index'] not in threats
        and region['strength'] >= 20
    ]
    if not own:
        return
    target = max(own, key=lambda region: region['strength'])
    _code, data = leader.call('post', '/api/territory-battle/structure/build', json={
        'region_index': target['index'],
        'structure_type': TERRITORY_STRUCTURE_VILLAGE,
    })
    if data and data.get('success'):
        log(f'{leader.name} построил деревню в «{target["name"]}» за {cost} нумов')


def greet_once(players, watch, clan_name):
    if watch.greeted:
        return
    defenders = [player for player in players if player.spec['role'] == 'defense']
    attackers = [player for player in players if player.spec['role'] == 'attack' and not player.spec['leader']]
    lines = [
        (players[0], f'«{clan_name}» на карте. В чужие толстые области без нужды не лезем.'),
    ]
    if defenders:
        lines.append((defenders[0], 'Слабые наши области держим мы, защитники.'))
    if attackers:
        lines.append((attackers[0], 'Чужие слабые области беру я. Если по нашим бьют — зовите.'))
    for player, text in lines:
        _code, data = player.call('post', '/api/clan/chat', json={'text': text})
        if not data or not data.get('success'):
            return
    watch.greeted = True
    watch.save()


def clan_has_structure(clan_id, regions, structures):
    return any(region['owner'] == clan_id and region['index'] in structures for region in regions)


def run_round(players, clan_id, watch, args, clan_name):
    players[0].client.get('/territory-battle')
    regions, structures = load_map()
    news, cleared = watch.observe(clan_id, regions)
    for line in news:
        log('Нападение: ' + line)
    for line in cleared:
        log(line)
    watch.save()

    users = []
    for player in players:
        user = load_user(player.username)
        if user and user['clan_id'] == clan_id:
            users.append((player, user))
    if not users:
        log('В клане никого из своих, круг пропущен')
        return False

    alert = bool(watch.threats)
    active_players = [player for player, _user in users]
    jobs = plan_round(active_players, regions, watch.threats, clan_id)
    log(f'«{clan_name}». {describe_plan(jobs, alert, active_players)}')
    update_marker(players[0], clan_id, jobs)

    registration_on, capture_on = battle_is_open()
    if not registration_on or not capture_on:
        log('Захват сейчас закрыт. Качаем навыки и ждём открытия карты.')

    army_active = False
    if registration_on and capture_on and users:
        _code, state = users[0][0].call('get', '/api/territory/demogorgons')
        army_active = bool(state and state.get('active'))
        if army_active:
            log('На карте армия Демогоргонов: её бьёт весь клан')

    did = bool(news or cleared)
    region_buff_used = set()
    has_structure = clan_has_structure(clan_id, regions, structures)
    leader = next((player for player, _user in users if player.spec['leader']), None)
    if leader:
        for player, user in users:
            maybe_tribute(player, user, leader, alert)
        users = [(player, load_user(player.username) or user) for player, user in users]
    for player, user in users:
        try:
            spend_skills(player, user)
            spend_abilities(player)
            user = load_user(player.username) or user
            job = jobs.get(player.username)
            if job and capture_on and registration_on:
                action, region = job
                key = (action, region['index'])
                allow_region = alert and key not in region_buff_used
                if allow_region:
                    region_buff_used.add(key)
                items = catalog(user['level'])
                user = prepare_for_fight(
                    player, user, job, alert, clan_id, items, allow_region, has_structure,
                )
                if player.spec['leader'] and alert:
                    user = curse_attackers(player, user, items, clan_id, watch.threats, regions)
                if army_active:
                    if attack_demogorgon(player, user, args.correct_chance, PEACE_ENERGY_RESERVE):
                        did = True
                    user = load_user(player.username) or user
                done, leveled = play_tasks(
                    player, user, job, alert, args.correct_chance, args.actions,
                )
                did = did or done > 0
                if leveled:
                    refreshed = load_user(player.username)
                    if refreshed:
                        spend_skills(player, refreshed)
                        spend_abilities(player)
                if not alert:
                    refreshed = load_user(player.username) or user
                    buy_gear(
                        player,
                        refreshed,
                        catalog(refreshed['level']),
                        spendable(refreshed['nums'], False, player.spec['leader'], has_structure),
                    )
        except Exception:
            log(f'{player.name}: ошибка хода\n{traceback.format_exc()}')

    if not alert:
        leader_user = load_user(players[0].username)
        if leader_user:
            maybe_build(players[0], clan_id, regions, structures, watch.threats, leader_user['nums'])

    regions, _structures = load_map()
    own = [region for region in regions if region['owner'] == clan_id and not region['locked']]
    strength = sum(region['strength'] for region in own)
    if did or alert:
        log(f'«{clan_name}» держит {len(own)} обл., суммарная прочность {strength}')
    return did


# Локальное время сервера (МСК). Коротко утром и в обед, долго вечером, ночью спят.
ACTIVE_PERIODS = (
    ((8, 0), (9, 0), 'утро'),
    ((13, 0), (14, 0), 'обед'),
    ((17, 0), (22, 0), 'вечер'),
)


def _clock_minutes(hour, minute):
    return hour * 60 + minute


def active_period(now=None):
    now = now or datetime.now()
    current = _clock_minutes(now.hour, now.minute)
    for (start_h, start_m), (end_h, end_m), name in ACTIVE_PERIODS:
        if _clock_minutes(start_h, start_m) <= current < _clock_minutes(end_h, end_m):
            return name
    return None


def next_active_start(now=None):
    now = now or datetime.now()
    current = _clock_minutes(now.hour, now.minute)
    today = now.replace(second=0, microsecond=0)
    upcoming = []
    for (start_h, start_m), _end, name in ACTIVE_PERIODS:
        if _clock_minutes(start_h, start_m) > current:
            upcoming.append((today.replace(hour=start_h, minute=start_m), name))
    if upcoming:
        return min(upcoming, key=lambda item: item[0])
    start_h, start_m = ACTIVE_PERIODS[0][0]
    tomorrow = today + timedelta(days=1)
    return tomorrow.replace(hour=start_h, minute=start_m), ACTIVE_PERIODS[0][2]


def wait_until_active():
    """Ждёт ближайшее окно игры. Пока кланы спят, по карте не ходят."""
    import time
    slept = False
    while not active_period():
        start, name = next_active_start()
        if not slept:
            log(f'Кланы спят до {start:%H:%M} ({name})')
            slept = True
        delay = (start - datetime.now()).total_seconds()
        if delay <= 0:
            continue
        time.sleep(min(delay, 30))
    if slept:
        log(f'Кланы проснулись: {active_period()}')


def main():
    parser = argparse.ArgumentParser(description='Кланы ботов играют в битву за территорию')
    parser.add_argument('--once', action='store_true', help='Один обход карты и выход')
    parser.add_argument('--correct-chance', type=float, default=0.75, help='Шанс верного ответа, 0..1')
    parser.add_argument('--interval', type=int, default=20, help='Пауза между обходами, секунды')
    parser.add_argument('--actions', type=int, default=0, help='Сколько задач на человека за обход. 0 — пока есть энергия')
    parser.add_argument('--password', default=None, help='Если задан, один пароль для всех кланов')
    args = parser.parse_args()
    if not 0 <= args.correct_chance <= 1:
        raise SystemExit('--correct-chance должен быть от 0 до 1')
    if args.interval < 5:
        raise SystemExit('--interval не меньше 5 секунд')

    playing = []
    for clan in CLANS:
        password = args.password or clan['password']
        log(f'Клан «{clan["name"]}». Пароль игроков задан в скрипте, в чат его не пишем.')
        for spec in clan['roster']:
            role = 'атака' if spec['role'] == 'attack' else 'защита'
            title = CLASS_TITLE.get(spec['ability_class'], spec['ability_class'])
            place = 'основатель' if spec['leader'] else role
            log(f'  {spec["character_name"]} ({spec["username"]}) — {place}, путь {title}')
        players = [ensure_player(spec, password) for spec in clan['roster']]
        clan_id = ensure_clan(players, clan['name'], clan['color'])
        watch = MapWatch(clan['state_path'])
        watch.load(clan_id)
        greet_once(players, watch, clan['name'])
        playing.append({
            'name': clan['name'],
            'players': players,
            'clan_id': clan_id,
            'watch': watch,
        })

    log('Расписание: утро 08:00–09:00, обед 13:00–14:00, вечер 17:00–22:00. В остальное время кланы спят.')
    idle = 0
    while True:
        try:
            if not args.once:
                wait_until_active()
            did = False
            threatened = False
            for clan in playing:
                did = run_round(clan['players'], clan['clan_id'], clan['watch'], args, clan['name']) or did
                threatened = threatened or bool(clan['watch'].threats)
        except KeyboardInterrupt:
            log('Остановились')
            return
        if args.once:
            return
        pause = args.interval
        if not did and not threatened:
            idle += 1
            pause = max(args.interval, 45)
            if idle % 4 == 1:
                log('Энергия копится, карта под присмотром')
        else:
            idle = 0
        try:
            import time
            time.sleep(pause)
        except KeyboardInterrupt:
            log('Остановились')
            return


if __name__ == '__main__':
    main()
