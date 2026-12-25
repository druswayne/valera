from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_from_directory, send_file, after_this_request, Response, has_app_context, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from werkzeug.exceptions import HTTPException
from datetime import datetime, timedelta
from functools import wraps
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from sqlalchemy import case, cast, Float, Index, and_, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
import json
import random
import os
import logging
from logging.handlers import RotatingFileHandler
import uuid

try:
    from generate_boss_tasks import (
        generate_expression_task,
        generate_territory_computations,
        generate_equation_task,
        generate_fraction_property_task,
        generate_common_denominator_task,
        generate_proper_improper_fraction_task,
        generate_add_sub_fractions_task,
        generate_mul_div_fractions_task,
        generate_territory_gcd_lcm_task,
        generate_territory_motion_task,
        generate_territory_fraction_word_task,
        generate_territory_two_unknowns_task,
        generate_territory_geometry_task,
        generate_territory_quantities_task,
        generate_territory_percent_task,
        generate_territory_variable_expr_task,
        generate_territory_multi_frac_task,
        generate_mixed_numbers_task,
        generate_joint_work_task,
        generate_decimal_fraction_conversion,
        generate_decimal_add_sub,
        generate_decimal_mul_div,
        generate_decimal_word_tasks,
    )
except ImportError:
    generate_expression_task = None
    generate_territory_computations = None
    generate_equation_task = None
    generate_fraction_property_task = None
    generate_common_denominator_task = None
    generate_proper_improper_fraction_task = None
    generate_add_sub_fractions_task = None
    generate_mul_div_fractions_task = None
    generate_territory_gcd_lcm_task = None
    generate_territory_motion_task = None
    generate_territory_fraction_word_task = None
    generate_territory_two_unknowns_task = None
    generate_territory_geometry_task = None
    generate_territory_quantities_task = None
    generate_territory_percent_task = None
    generate_territory_variable_expr_task = None
    generate_territory_multi_frac_task = None
    generate_mixed_numbers_task = None
    generate_joint_work_task = None
    generate_decimal_fraction_conversion = None
    generate_decimal_add_sub = None
    generate_decimal_mul_div = None
    generate_decimal_word_tasks = None
import re
import shutil
from html import escape as html_escape

from ban_filter import filter_chat_text
import tempfile
from dotenv import load_dotenv

load_dotenv()
current_path = os.path.dirname(__file__)
os.chdir(current_path)

# Настройка логирования
LOG_FILE_PATH = os.path.join(current_path, 'app.log')
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'


def configure_logging():
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    formatter = logging.Formatter(LOG_FORMAT)
    absolute_log_path = os.path.abspath(LOG_FILE_PATH)

    file_handler_exists = any(
        isinstance(handler, RotatingFileHandler)
        and os.path.abspath(getattr(handler, 'baseFilename', '')) == absolute_log_path
        for handler in root_logger.handlers
    )
    if not file_handler_exists:
        file_handler = RotatingFileHandler(
            LOG_FILE_PATH,
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    stream_handler_exists = any(
        type(handler) is logging.StreamHandler
        for handler in root_logger.handlers
    )
    if not stream_handler_exists:
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(logging.INFO)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    # Успешный тик раз в 2 секунды забивает app.log. Ошибки планировщика остаются.
    logging.getLogger('apscheduler.executors.default').setLevel(logging.WARNING)
    logging.getLogger('territory_bots').setLevel(logging.INFO)


configure_logging()
logger = logging.getLogger(__name__)

def now_utc_plus_3():
    """Текущее время сервера (локальный часовой пояс, например MSK) для сохранения времени решения."""
    return datetime.now()

def list_animation_frame_urls(animation_name: str):
    """
    Возвращает отсортированный список URL кадров анимации из static/animation/<animation_name>/.
    Поддерживает изменение количества кадров и замену файлов без правок в шаблонах.
    """
    folder = os.path.join(app.root_path, 'static', 'animation', animation_name)
    try:
        filenames = [
            f for f in os.listdir(folder)
            if os.path.isfile(os.path.join(folder, f)) and f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))
        ]
    except FileNotFoundError:
        return []

    def sort_key(name: str):
        stem = os.path.splitext(name)[0]
        # Если имя файла — число (1.png, 10.png), сортируем по числу
        if stem.isdigit():
            return (0, int(stem))
        # Иначе — лексикографически
        return (1, stem.lower())

    filenames.sort(key=sort_key)
    return [url_for('static', filename=f'animation/{animation_name}/{fn}') for fn in filenames]

app = Flask(__name__)
app.logger.handlers = logging.getLogger().handlers
app.logger.setLevel(logging.INFO)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-here')
# Подключение к БД из .env (PostgreSQL 15)
_db_uri = os.getenv('SQLALCHEMY_DATABASE_URI', '').strip().strip("'").strip('"')
if not _db_uri:
    raise ValueError("В файле .env должна быть задана переменная SQLALCHEMY_DATABASE_URI (например: postgresql://postgres:1@localhost:5432/data)")
app.config['SQLALCHEMY_DATABASE_URI'] = _db_uri
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Настройки пула для оптимальной работы с PostgreSQL
# Настройки пула и соединения для PostgreSQL (в т.ч. при высокой нагрузке)
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 20,
    'max_overflow': 30,
    'pool_timeout': 30,
    'pool_recycle': 1800,
    'pool_pre_ping': True,
    'echo': False,
    'pool_use_lifo': True,
    'connect_args': {
        'connect_timeout': 10,
        'application_name': 'valera_app',
        'options': '-c statement_timeout=30000 -c lock_timeout=10000',
    }
}
app.config['UPLOAD_FOLDER'] = 'static/uploads/tasks'
app.config['AVATAR_FOLDER'] = 'static/uploads/avatars'
app.config['CLAN_FLAG_FOLDER'] = 'static/uploads/clan_flags'
app.config['SHOP_IMAGE_FOLDER'] = 'static/uploads/shop'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

# --- Настройки производительности (битва за территорию и общие) ---
# Кэш настроек битвы (registration_enabled, capture_*) в секундах — меньше обращений к БД при пиковой нагрузке
app.config['TERRITORY_SETTINGS_CACHE_SECONDS'] = int(os.getenv('TERRITORY_SETTINGS_CACHE_SECONDS', '60'))
# Отключить красивый JSON (меньше размер ответов API)
app.config['JSONIFY_PRETTYPRINT_REGULAR'] = False
# Кэширование статики в браузере (секунды); для карты/картинок битвы за территорию
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = int(os.getenv('SEND_FILE_MAX_AGE_DEFAULT', '3600'))

# Константа стоимости разблокировки GIF-флага клана (в Нумах)
CLAN_GIF_FLAG_PRICE = 15_000

# Константа стоимости изменения названия клана (в Нумах)
CLAN_RENAME_PRICE = 12_000

# Максимальное число участников клана по умолчанию (включая создателя)
CLAN_DEFAULT_MAX_MEMBERS = 10

# Верхний предел: создатель не может увеличить размер клана больше чем до этого числа
CLAN_MAX_MEMBERS_LIMIT = 20

# Стоимость одного дополнительного места в клане (в Нумах)
CLAN_EXTRA_SLOT_PRICE = 6_000

# Длительность штрафа за исключение участника: в течение этого времени клан не может принимать новых участников (часы)
CLAN_ACCEPT_BAN_HOURS = 1


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    if isinstance(error, HTTPException):
        return error
    logger.exception(
        "Необработанная ошибка. method=%s path=%s remote_addr=%s",
        request.method,
        request.path,
        request.remote_addr
    )
    return jsonify({'error': 'Внутренняя ошибка сервера'}), 500

# Длительность штрафа для игрока, покинувшего клан: не может вступать в другой клан и подавать заявки (часы)
USER_CLAN_JOIN_BAN_HOURS = 1

# Стоимость изменения имени персонажа в личном кабинете (в Нумах)
CHARACTER_RENAME_PRICE = 8_000

# Разрешённые расширения для загрузки флага клана по умолчанию (без GIF)
CLAN_FLAG_BASE_EXTENSIONS = {'png', 'jpg', 'jpeg'}

# Максимальная длина названия клана (для создания и переименования)
MAX_CLAN_NAME_LENGTH = 20


def _avatar_static_filename(avatar_filename):
    """Путь для url_for('static', filename=...): убирает лишний 'static/' если есть."""
    if not avatar_filename:
        return None
    s = avatar_filename.strip()
    if s.startswith('static/'):
        s = s[len('static/'):]
    return s

# Константы валидации
MAX_USER_NAME_LENGTH = 20   # максимум символов для имени персонажа (регистрация, кабинет)
MIN_USER_NAME_LENGTH = 2

# Настройка планировщика задач (используем ту же БД PostgreSQL)
jobstores = {
    'default': SQLAlchemyJobStore(url=_db_uri)
}
executors = {
    'default': ThreadPoolExecutor(20)
}
job_defaults = {
    'coalesce': False,
    'max_instances': 3
}
scheduler = BackgroundScheduler(jobstores=jobstores, executors=executors, job_defaults=job_defaults)

db = SQLAlchemy(app)

# Уникальный идентификатор экземпляра приложения (для распределённого лока планировщика)
SCHEDULER_INSTANCE_ID = f"{os.getenv('HOSTNAME', 'host')}:{os.getpid()}:{uuid.uuid4().hex[:8]}"

# Настройка Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Пожалуйста, войдите в систему для доступа к этой странице.'
login_manager.login_message_category = 'info'


def _public_base_url():
    """Внешний адрес сайта для sitemap и canonical. PUBLIC_BASE_URL в .env перекрывает запрос."""
    explicit = (os.getenv('PUBLIC_BASE_URL') or '').strip().rstrip('/')
    if explicit:
        return explicit
    proto = (request.headers.get('X-Forwarded-Proto') or request.scheme or 'https').split(',')[0].strip()
    host = (request.headers.get('X-Forwarded-Host') or request.host or '').split(',')[0].strip()
    return f'{proto}://{host}'


def _seo_robots_for_request():
    path = request.path or '/'
    private = (
        path.startswith('/admin')
        or path.startswith('/api/')
        or path.startswith('/cabinet')
        or path.startswith('/pvp-')
        or path.startswith('/class/')
        or path.startswith('/chest-test')
        or path.startswith('/logout')
        or path.startswith('/uploads/')
        or path.startswith('/change-password')
    )
    return 'noindex, nofollow' if private else 'index, follow'


def _canonical_url():
    base = _public_base_url()
    if request.path == '/game-rating':
        tab = request.args.get('tab', 'clans')
        if tab not in ('clans', 'pve', 'pvp'):
            tab = 'clans'
        return f'{base}/game-rating?tab={tab}'
    return base + (request.path or '/')


@app.context_processor
def inject_seo():
    return {
        'seo_base_url': _public_base_url(),
        'canonical_url': _canonical_url(),
        'seo_robots': _seo_robots_for_request(),
        'og_image_url': _public_base_url() + url_for('static', filename='logo.png'),
    }


# Страницы, которые имеет смысл отдавать поисковикам. Закрытые и служебные сюда не входят.
SITEMAP_PAGES = (
    ('territory_battle_page', {}, '1.0', 'daily'),
    ('territory_battle_rules', {}, '0.8', 'monthly'),
    ('territory_clan_search_page', {}, '0.7', 'daily'),
    ('game_rating_page', {'tab': 'clans'}, '0.8', 'daily'),
    ('game_rating_page', {'tab': 'pve'}, '0.7', 'daily'),
    ('game_rating_page', {'tab': 'pvp'}, '0.7', 'daily'),
    ('game_updates_page', {}, '0.6', 'weekly'),
    ('raid_boss_page', {}, '0.6', 'weekly'),
    ('weekly_task', {}, '0.6', 'weekly'),
    ('register', {}, '0.5', 'monthly'),
    ('login', {}, '0.4', 'monthly'),
)


@app.route('/robots.txt')
def robots_txt():
    base = _public_base_url()
    body = (
        'User-agent: *\n'
        'Allow: /\n'
        'Disallow: /admin\n'
        'Disallow: /api/\n'
        'Disallow: /cabinet\n'
        'Disallow: /pvp-arena\n'
        'Disallow: /pvp-duel/\n'
        'Disallow: /class/\n'
        'Disallow: /chest-test\n'
        'Disallow: /logout\n'
        'Disallow: /uploads/\n'
        '\n'
        f'Sitemap: {base}/sitemap.xml\n'
    )
    return Response(body, mimetype='text/plain; charset=utf-8')


@app.route('/sitemap.xml')
def sitemap_xml():
    base = _public_base_url()
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for endpoint, values, priority, freq in SITEMAP_PAGES:
        loc = html_escape(base + url_for(endpoint, **values), quote=True)
        parts.append(
            f'<url><loc>{loc}</loc><changefreq>{freq}</changefreq><priority>{priority}</priority></url>'
        )
    parts.append('</urlset>')
    return Response('\n'.join(parts), mimetype='application/xml; charset=utf-8')

# Модели

# Звания в клане
CLAN_RANK_VASSAL = 'vassal'
CLAN_RANK_KNIGHT = 'knight'
CLAN_RANK_BARON = 'baron'
CLAN_RANK_COUNT = 'count'
CLAN_RANK_MARQUIS = 'marquis'
CLAN_RANK_DUKE = 'duke'

CLAN_RANK_TITLES = {
    CLAN_RANK_VASSAL: 'Вассал',
    CLAN_RANK_KNIGHT: 'Рыцарь',
    CLAN_RANK_BARON: 'Барон',
    CLAN_RANK_COUNT: 'Граф',
    CLAN_RANK_MARQUIS: 'Маркиз',
    CLAN_RANK_DUKE: 'Герцог',
}


class Clan(db.Model):
    """Клан — участник битвы за территорию"""
    __tablename__ = 'clan'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    color = db.Column(db.String(20), default='#6b7280', nullable=False)
    flag_filename = db.Column(db.String(255), nullable=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    can_use_gif_flag = db.Column(db.Boolean, default=False, nullable=False)
    max_members = db.Column(db.Integer, default=CLAN_DEFAULT_MAX_MEMBERS, nullable=False)
    accept_ban_until = db.Column(db.DateTime, nullable=True)  # штраф: до этого времени нельзя принимать новых участников
    created_at = db.Column(db.DateTime, default=datetime.now)

    owner = db.relationship('User', foreign_keys=[owner_id], backref=db.backref('owned_clan', uselist=False), lazy=True)
    members_rel = db.relationship('User', back_populates='clan_obj', foreign_keys='User.clan_id', lazy=True)  # участники клана
    join_requests = db.relationship('ClanJoinRequest', backref='clan', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'color': self.color,
            'flag_url': url_for('static', filename=_avatar_static_filename(self.flag_filename)) if self.flag_filename else None,
            'owner_id': self.owner_id,
            'member_count': User.query.filter_by(clan_id=self.id).count(),
            'max_members': self.max_members,
            'can_use_gif_flag': self.can_use_gif_flag,
            'accept_ban_until': self.accept_ban_until.isoformat() if self.accept_ban_until else None,
        }


class ClanJoinRequest(db.Model):
    """Заявка на вступление в клан"""
    __tablename__ = 'clan_join_request'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)  # pending, accepted, rejected
    message = db.Column(db.String(100), nullable=True)  # сообщение владельцу клана (до 100 символов)
    created_at = db.Column(db.DateTime, default=datetime.now)

    user = db.relationship('User', backref='clan_join_requests', lazy=True)


class ClanSearchChatMessage(db.Model):
    """Сообщение в общем чате страницы «Поиск клана». Лимит: 1 сообщение до 100 символов раз в 5 минут на пользователя."""
    __tablename__ = 'clan_search_chat_message'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    text = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    user = db.relationship('User', backref=db.backref('clan_search_chat_messages', lazy=True))


class ClanRecruitmentAd(db.Model):
    """Объявление о найме в клан (поиск клана в битве за территорию). Одно на клан."""
    __tablename__ = 'clan_recruitment_ad'
    id = db.Column(db.Integer, primary_key=True)
    clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=False, unique=True)
    text = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    clan = db.relationship('Clan', backref=db.backref('recruitment_ad', uselist=False, cascade='all, delete-orphan'), lazy=True)


class ClanChatMessage(db.Model):
    """Сообщение в чате клана"""
    __tablename__ = 'clan_chat_message'
    id = db.Column(db.Integer, primary_key=True)
    clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    clan = db.relationship('Clan', backref=db.backref('chat_messages', lazy=True, order_by='ClanChatMessage.created_at'))
    user = db.relationship('User', backref='clan_chat_messages', lazy=True)


class TerritoryAdminChatMessage(db.Model):
    """Сообщение в чате с администратором (битва за территорию). Лимит текста: 200 символов. Тред: user_id (авторизованный) или guest_key (гость)."""
    __tablename__ = 'territory_admin_chat_message'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # владелец треда (None для гостя)
    guest_key = db.Column(db.String(64), nullable=True, index=True)  # ключ гостя (если user_id пуст)
    author_name = db.Column(db.String(200), nullable=True)  # имя отправителя (от пользователя) или None для админа
    text = db.Column(db.String(200), nullable=False)
    is_from_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    user = db.relationship('User', backref=db.backref('territory_admin_chat_messages', lazy=True, order_by='TerritoryAdminChatMessage.created_at'))


# PvP Арена
PVP_ARENA_INACTIVITY_MINUTES = 5  # после скольких минут неактивности считать вышедшим с арены


class PvPArenaPresence(db.Model):
    """Кто сейчас на PvP арене (вошёл в арену)."""
    __tablename__ = 'pvp_arena_presence'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    entered_at = db.Column(db.DateTime, default=datetime.now)
    last_seen_at = db.Column(db.DateTime, default=datetime.now)  # обновляется при любом запросе с арены

    user = db.relationship('User', backref=db.backref('pvp_arena_presence', uselist=False, lazy=True, cascade='all, delete-orphan'))


class PvPArenaChatMessage(db.Model):
    """Сообщение в общем чате арены (видят только те, кто на арене)."""
    __tablename__ = 'pvp_arena_chat_message'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    user = db.relationship('User', backref='pvp_arena_chat_messages', lazy=True)


class PvPDuelChallenge(db.Model):
    """Вызов на дуэль (ожидает принятия/отказа)."""
    __tablename__ = 'pvp_duel_challenge'
    id = db.Column(db.Integer, primary_key=True)
    challenger_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    defender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)  # pending, accepted, declined
    wager = db.Column(db.Integer, default=0, nullable=False)  # ставка в нумах (0 = без ставки, для старых записей)
    created_at = db.Column(db.DateTime, default=datetime.now)

    challenger = db.relationship('User', foreign_keys=[challenger_id], lazy=True)
    defender = db.relationship('User', foreign_keys=[defender_id], lazy=True)


class PvPDuel(db.Model):
    """Активная или завершённая дуэль."""
    __tablename__ = 'pvp_duel'
    id = db.Column(db.Integer, primary_key=True)
    challenger_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    defender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    challenger_health = db.Column(db.Integer, nullable=False)
    defender_health = db.Column(db.Integer, nullable=False)
    challenger_max_health = db.Column(db.Integer, nullable=False)
    defender_max_health = db.Column(db.Integer, nullable=False)
    current_turn_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # чей ход отвечать на задачу
    status = db.Column(db.String(20), default='active', nullable=False)  # active, finished
    winner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    wager = db.Column(db.Integer, default=0, nullable=False)  # ставка в нумах (списана с обоих при старте)
    created_at = db.Column(db.DateTime, default=datetime.now)
    finished_at = db.Column(db.DateTime, nullable=True)
    # Покупка-приз за дуэль (UserShopPurchase.id), если есть победитель
    reward_purchase_id = db.Column(db.Integer, nullable=True)

    challenger = db.relationship('User', foreign_keys=[challenger_id], lazy=True)
    defender = db.relationship('User', foreign_keys=[defender_id], lazy=True)
    winner = db.relationship('User', foreign_keys=[winner_id], lazy=True)


# Константы уровней и урона
# Базовые характеристики (без вложенных очков навыков)
USER_BASE_DAMAGE = 5
USER_BASE_DEFENSE = 5
USER_BASE_ENERGY = 15
INITIAL_SKILL_POINTS = 10
SKILL_POINTS_PER_LEVEL = 3
USER_MAX_LEVEL = 1000
# Боты бьют и держат области на 80% слабее обычного игрока: остаётся 20% силы.
TERRITORY_BOT_POWER_FACTOR = 0.2
TERRITORY_BOT_USERNAMES = frozenset({
    'severok', 'morozko', 'karas', 'belka', 'kremen', 'vyuga', 'buran', 'tuman', 'iskra',
    'mayak', 'shkval', 'shtil', 'rif', 'chaika', 'briz', 'parus', 'buhta', 'volna',
    'yakor', 'kryuk', 'kompas', 'bochka', 'smola', 'kil', 'tros', 'trum', 'rul',
    'baryga', 'fishka', 'kozyr', 'ten', 'moneta', 'lot', 'kurs', 'sklad', 'stavka',
})

# Базовый XP за уровень после 10-го (удвоено от базовых 64/40)
XP_BASE_PER_LEVEL = 128
# Ускоренная прокачка до 10 уровня
XP_BASE_PER_LEVEL_BELOW_10 = 80
# Пороги опыта: 1.2 = прокачка на 20% медленнее (нужно на 20% больше XP на уровень)
XP_LEVEL_THRESHOLD_MULTIPLIER = 1.2

# Демогоргоны (особый предмет)
DEMOGORGON_MAX_HEALTH = 100_000
DEMOGORGON_DAMAGE_TICK_SECONDS = 2
DEMOGORGON_DAMAGE_PER_TICK = 150  # урон по силе области за один тик
DEMOGORGON_MIN_MOVE_MINUTES = 5
DEMOGORGON_MAX_MOVE_MINUTES = 10
DEMOGORGON_REWARD_NUMS = 100_000

# Лок планировщика (распределённый)
SCHEDULER_LOCK_TTL_SECONDS = 60
SCHEDULER_LOCK_RENEW_SECONDS = 20

def xp_required_for_level(level):
    """Суммарный опыт для достижения уровня level.

    Уровни 2–10: база 40 (ускоренная ранняя прокачка).
    Уровни 11+: база 64 за уровень, при этом переход 10→11 равен 64*11 (704),
    чтобы не было скачка по сравнению с 11→12 и далее.
    Итоговые пороги умножаются на XP_LEVEL_THRESHOLD_MULTIPLIER.
    """
    if level <= 1:
        return 0
    if level <= 10:
        base = XP_BASE_PER_LEVEL_BELOW_10 * level * (level - 1) // 2
    else:
        # Суммарный XP на 10-м уровне + сумма 64*i для i=11..level
        total_at_10 = XP_BASE_PER_LEVEL_BELOW_10 * 10 * 9 // 2
        base = total_at_10 + 64 * (level * (level + 1) - 110)
    return int(base * XP_LEVEL_THRESHOLD_MULTIPLIER)

def xp_to_next_level(current_level):
    """Опыт, нужный для перехода с current_level на current_level+1.

    Считается как разница суммарного опыта между следующим и текущим уровнем,
    чтобы совпадать с логикой xp_required_for_level и корректно работать
    на границе 10+ уровней.
    """
    current_level = max(1, int(current_level or 1))
    if current_level >= USER_MAX_LEVEL:
        return 0
    return xp_required_for_level(current_level + 1) - xp_required_for_level(current_level)

def level_from_experience(experience):
    """Уровень персонажа по суммарному опыту (обратная к xp_required_for_level)."""
    exp = max(0, int(experience or 0))
    if exp <= 0:
        return 1
    for n in range(USER_MAX_LEVEL, 0, -1):
        if xp_required_for_level(n) <= exp:
            return n
    return 1

def user_damage_by_level(level):
    """Урон персонажа (legacy). Используйте user.damage."""
    return USER_BASE_DAMAGE

def skill_points_total_for_level(level):
    """Всего очков навыков на уровне level."""
    return INITIAL_SKILL_POINTS + max(0, level - 1) * SKILL_POINTS_PER_LEVEL


# Базовая награда в Нумах за правильное решение задачи на карте (до баффов/дебаффов региона).
# 0.8 = на 20% меньше относительно прежней формулы.
TASK_NUMS_REWARD_MULTIPLIER = 0.8


def nums_reward_range_for_level(level):
    """Диапазон награды в Нумах за правильное решение задачи в зависимости от уровня. Возвращает (min_nums, max_nums)."""
    level = max(1, min(USER_MAX_LEVEL, int(level or 1)))
    base = 40 + level * 5
    spread = 5 + level // 3
    low = max(10, base - spread)
    high = base + spread
    return (low, high)


def roll_nums_reward(level):
    """Случайная награда в Нумах за правильное решение с разбросом по уровню (с учётом TASK_NUMS_REWARD_MULTIPLIER)."""
    low, high = nums_reward_range_for_level(level)
    raw = random.randint(low, high)
    return max(0, int(round(raw * TASK_NUMS_REWARD_MULTIPLIER)))


class TerritoryTask(db.Model):
    """Задача для битвы за территорию (с опытом за решение)"""
    __tablename__ = 'territory_task'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    text = db.Column(db.Text, nullable=False)
    correct_answer = db.Column(db.String(200), nullable=False)
    image_filename = db.Column(db.String(255), nullable=True)
    xp_reward = db.Column(db.Integer, default=10, nullable=False)

    def to_dict_public(self):
        """Без правильного ответа — для выдачи клиенту"""
        d = {
            'id': self.id,
            'title': self.title,
            'text': self.text,
            'image_url': url_for('static', filename=self.image_filename) if self.image_filename else None,
            'xp_reward': self.xp_reward
        }
        if self.title == 'Основное свойство дроби' and '|' in (self.correct_answer or ''):
            d['answer_type'] = 'fraction'
        if self.title == 'Общий знаменатель' and self.correct_answer and self.correct_answer.count('|') >= 3:
            d['answer_type'] = 'common_denominator'
        if self.title == 'Правильные/неправильные дроби' and self.correct_answer and '|' in self.correct_answer:
            d['answer_type'] = 'mixed_fraction' if self.correct_answer.count('|') == 2 else 'fraction'
        if self.title in ('Сложение и вычитание дробей', 'Умножение и деление дробей', 'Смешанные числа'):
            d['answer_type'] = 'add_sub_fractions'
            if self.correct_answer and '|' in self.correct_answer:
                parts = self.correct_answer.split('|')
                d['int_part_zero'] = (len(parts) >= 1 and parts[0].strip() == '0')
        if self.title == 'Перевод дробей' and self.correct_answer and self.correct_answer.count('|') == 2:
            d['answer_type'] = 'mixed_fraction'
            parts = self.correct_answer.split('|')
            d['int_part_zero'] = (len(parts) >= 1 and parts[0].strip() == '0')
        return d


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    character_name = db.Column(db.String(200), nullable=True)
    avatar_filename = db.Column(db.String(255), nullable=True)
    clan_id = db.Column(
        db.Integer,
        db.ForeignKey('clan.id', use_alter=True, name='fk_user_clan_id'),
        nullable=True,
    )
    clan_rank = db.Column(db.String(20), nullable=True)
    level = db.Column(db.Integer, default=1, nullable=False)
    experience = db.Column(db.Integer, default=0, nullable=False)
    damage_skill = db.Column(db.Integer, default=0, nullable=False)
    defense_skill = db.Column(db.Integer, default=0, nullable=False)
    energy_skill = db.Column(db.Integer, default=0, nullable=False)
    current_energy = db.Column(db.Integer, nullable=True)  # None = полный запас
    energy_last_refill_at = db.Column(db.DateTime, nullable=True)  # время последнего восстановления
    nums_balance = db.Column(db.Integer, default=0, nullable=False)  # Нумы (валюта за правильные решения задач)
    clan_join_ban_until = db.Column(db.DateTime, nullable=True)  # штраф после выхода из клана: до этого времени нельзя вступать в клан и подавать заявки
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    ability_class = db.Column(db.String(20), nullable=True)  # warrior|guardian|sage|tactician|duelist
    created_at = db.Column(db.DateTime, default=datetime.now)

    clan_obj = db.relationship('Clan', back_populates='members_rel', foreign_keys=[clan_id], lazy=True)
    territory_stats_rel = db.relationship('UserTerritoryStats', backref='user', uselist=False, lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def clan_title(self):
        """Человекочитаемое звание пользователя в клановой системе."""
        # Пользователь без клана
        if not self.clan_id:
            return 'Бродяга'
        # Владелец клана
        if self.clan_obj and self.id == self.clan_obj.owner_id:
            return 'Великий князь'
        # Обычные звания
        rank = self.clan_rank or CLAN_RANK_VASSAL
        return CLAN_RANK_TITLES.get(rank, CLAN_RANK_TITLES[CLAN_RANK_VASSAL])

    def get_territory_stats(self):
        """Получить статистику по территории (создаёт запись при необходимости)"""
        stats = UserTerritoryStats.query.filter_by(user_id=self.id).first()
        if not stats:
            stats = UserTerritoryStats(user_id=self.id)
            db.session.add(stats)
            db.session.flush()
        return stats

    def add_experience(self, xp):
        """Добавить опыт; возвращает (new_level, leveled_up)."""
        self.experience = (self.experience or 0) + xp
        new_level = self.level or 1
        while new_level < USER_MAX_LEVEL and self.experience >= xp_required_for_level(new_level + 1):
            new_level += 1
        old_level = self.level or 1
        self.level = new_level
        return new_level, new_level > old_level

    def _territory_bot_power(self, value):
        """У ботов битвы урон и защита составляют 20% от обычных."""
        if (self.username or '') not in TERRITORY_BOT_USERNAMES:
            return value
        return max(1, int(round(int(value or 0) * TERRITORY_BOT_POWER_FACTOR)))

    @property
    def damage(self):
        """Текущий урон персонажа: база + навыки + снаряжение + умения."""
        base = USER_BASE_DAMAGE + (self.damage_skill or 0)
        try:
            bonuses = _get_equipment_bonuses(self.id)
            ab = _get_ability_bonuses(self.id)
            value = base + int(bonuses.get('damage_add', 0) or 0) + int(ab.get('damage_add', 0) or 0)
        except Exception:
            value = base
        return self._territory_bot_power(value)

    @property
    def defense(self):
        """Защита: база + навыки + снаряжение + умения."""
        base = USER_BASE_DEFENSE + (self.defense_skill or 0)
        try:
            bonuses = _get_equipment_bonuses(self.id)
            ab = _get_ability_bonuses(self.id)
            value = base + int(bonuses.get('defense_add', 0) or 0) + int(ab.get('defense_add', 0) or 0)
        except Exception:
            value = base
        return self._territory_bot_power(value)

    @property
    def energy(self):
        """Макс. энергия: база + навыки + снаряжение + умения."""
        base = USER_BASE_ENERGY + (self.energy_skill or 0)
        try:
            bonuses = _get_equipment_bonuses(self.id)
            ab = _get_ability_bonuses(self.id)
            return base + int(bonuses.get('max_energy_add', 0) or 0) + int(ab.get('max_energy_add', 0) or 0)
        except Exception:
            return base

    def ensure_energy_refill(self):
        """Восстанавливать энергию каждые 30 мин на 20% от макс."""
        now = datetime.now()
        max_e = self.energy
        last = self.energy_last_refill_at
        if last is None:
            if self.current_energy is None:
                self.current_energy = max_e
            self.energy_last_refill_at = now
            return
        elapsed_min = (now - last).total_seconds() / 60.0
        intervals = int(elapsed_min // 30)
        if intervals <= 0:
            return
        per_interval = max(1, round(max_e * 0.2))
        cur = self.current_energy if self.current_energy is not None else max_e
        self.current_energy = min(max_e, cur + intervals * per_interval)
        self.energy_last_refill_at = last + timedelta(minutes=intervals * 30)

    @property
    def current_energy_value(self):
        """Текущая энергия (после ensure_energy_refill)."""
        self.ensure_energy_refill()
        if self.current_energy is None:
            return self.energy
        return max(0, self.current_energy)

    @property
    def skill_points_total(self):
        """Всего очков навыков (старт 10 + за уровни)."""
        return skill_points_total_for_level(self.level or 1)

    @property
    def skill_points_available(self):
        """Свободные очки навыков."""
        spent = (self.damage_skill or 0) + (self.defense_skill or 0) + (self.energy_skill or 0)
        return max(0, self.skill_points_total - spent)

    @property
    def xp_in_current_level(self):
        """Опыт в рамках текущего уровня (от начала уровня до следующего)."""
        total = self.experience or 0
        base = xp_required_for_level(self.level or 1)
        return total - base

    @property
    def xp_needed_for_next_level(self):
        """Опыт, нужный для следующего уровня (в рамках текущего)."""
        return xp_to_next_level(self.level or 1)

    @property
    def total_damage_dealt(self):
        stats = UserTerritoryStats.query.filter_by(user_id=self.id).first()
        return (stats.total_damage_dealt or 0) if stats else 0

    @property
    def total_influence_points(self):
        stats = UserTerritoryStats.query.filter_by(user_id=self.id).first()
        return (stats.total_influence_points or 0) if stats else 0


class UserTerritoryStats(db.Model):
    """Статистика пользователя в битве за территорию"""
    __tablename__ = 'user_territory_stats'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)
    total_damage_dealt = db.Column(db.Integer, default=0, nullable=False)  # урон при атаке чужих областей
    total_influence_points = db.Column(db.Integer, default=0, nullable=False)  # очки при защите своей области


class UserStatCounter(db.Model):
    """Счётчики для достижений и статистики."""
    __tablename__ = 'user_stat_counter'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    counter_key = db.Column(db.String(80), nullable=False)
    value = db.Column(db.Integer, default=0, nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'counter_key', name='uq_user_stat_counter'),)


class UserAchievement(db.Model):
    """Разблокированные достижения."""
    __tablename__ = 'user_achievement'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    achievement_code = db.Column(db.String(80), nullable=False)
    unlocked_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'achievement_code', name='uq_user_achievement'),)


class UserAbility(db.Model):
    """Прокачанные умения (дерево навыков RPG)."""
    __tablename__ = 'user_ability'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    ability_code = db.Column(db.String(50), nullable=False)
    rank = db.Column(db.Integer, default=0, nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'ability_code', name='uq_user_ability'),)


# --- Лавка предметов (усиления / проклятия / снаряжение / особое), покупка за Нумы ---
SHOP_CATEGORY_ENHANCEMENT = 'enhancement'
SHOP_CATEGORY_CURSE = 'curse'
SHOP_CATEGORY_EQUIPMENT = 'equipment'
# Особые предметы (кастомные эффекты, не завязанные на таблицу эффектов)
SHOP_CATEGORY_SPECIAL = 'special'
SHOP_CATEGORY_CHEST = 'chest'
# special_type: свиток заточки оружия (обрабатывается в кабинете, не через _use_special_shop_item)
SPECIAL_TYPE_WEAPON_ENCHANT_SCROLL = 'weapon_enchant_scroll'
# Заточка оружия: к каждому числовому бонусу оружия добавляется level * это значение * база
# (напр. атака 5 и +4 → 5 + 4 * 0.2 * 5 = 9). Эквивалентно: база * (1 + level * это значение).
WEAPON_ENCHANT_STAT_MULT_PER_LEVEL = 0.20

SHOP_EFFECT_TYPES = ['damage', 'defense', 'current_energy', 'max_energy', 'xp_reward', 'nums_reward']

# Тип сундука (лавка): влияет только на визуальную тему анимации открытия
CHEST_TYPE_VERY_RARE = 'very_rare'
CHEST_TYPE_RARE = 'rare'
CHEST_TYPE_NORMAL = 'normal'
CHEST_TYPES = (CHEST_TYPE_VERY_RARE, CHEST_TYPE_RARE, CHEST_TYPE_NORMAL)

# Веса вариантов дропа при розыгрыше (отдельно от типа сундука)
CHEST_DROP_CHANCE_TIER_VERY_LOW = 'very_low'
CHEST_DROP_CHANCE_TIER_MEDIUM = 'medium'
CHEST_DROP_CHANCE_TIER_HIGH = 'high'
CHEST_DROP_CHANCE_WEIGHTS = {
    CHEST_DROP_CHANCE_TIER_VERY_LOW: 1,
    CHEST_DROP_CHANCE_TIER_MEDIUM: 5,
    CHEST_DROP_CHANCE_TIER_HIGH: 25,
}


# Контекст лавки: territory = битва за территорию (кабинет), game = лавка призов на странице игры
SHOP_CONTEXT_TERRITORY = 'territory'
SHOP_CONTEXT_GAME = 'game'


class ShopItem(db.Model):
    """Товар лавки: усиление/проклятие/особое (territory) или приз в прайсе (game)."""
    __tablename__ = 'shop_item'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    image_filename = db.Column(db.String(255), nullable=True)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Integer, nullable=False, default=0)  # в Нумах (territory) или в монетах (game)
    # enhancement / curse / equipment / special (territory) или для game
    category = db.Column(db.String(20), nullable=False)
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    shop_context = db.Column(db.String(20), nullable=False, default=SHOP_CONTEXT_TERRITORY)  # territory | game
    created_at = db.Column(db.DateTime, default=datetime.now)
    # Для предметов категории equipment: слот снаряжения (helmet, chest, pants, gloves, boots, weapon)
    equipment_slot = db.Column(db.String(20), nullable=True)
    # Для снаряжения: грейд (d, c, b, a, s) — для группировки и сортировки в лавке
    grade = db.Column(db.String(5), nullable=True)
    # Для категории special: тип особого предмета (например, очистка карты)
    special_type = db.Column(db.String(50), nullable=True)
    # --- Сундуки (category=chest): тип сундука и картинка «открытого» состояния
    chest_type = db.Column(db.String(20), nullable=True)  # very_rare | rare | normal
    chest_image_open_filename = db.Column(db.String(255), nullable=True)
    effects = db.relationship('ShopItemEffect', backref='shop_item', lazy=True, cascade='all, delete-orphan')
    chest_drop_options = db.relationship(
        'ShopChestDropOption',
        foreign_keys='ShopChestDropOption.shop_item_id',
        back_populates='chest_shop_item',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='ShopChestDropOption.sort_order',
    )

    def to_dict(self):
        """Для совместимости со старым API (game, api/shop-items)."""
        return {'id': self.id, 'name': self.name, 'price': self.price}


# Действие предмета лавки территории: self = личное, clan = на весь клан, region = на область
SHOP_EFFECT_TARGET_SELF = 'self'
SHOP_EFFECT_TARGET_CLAN = 'clan'
SHOP_EFFECT_TARGET_REGION = 'region'


class ShopItemEffect(db.Model):
    """Один эффект товара: тип (атака/защита/...), % изменения, действие (self/clan/region), длительность в минутах (NULL = без ограничения)"""
    __tablename__ = 'shop_item_effect'
    id = db.Column(db.Integer, primary_key=True)
    shop_item_id = db.Column(db.Integer, db.ForeignKey('shop_item.id'), nullable=False)
    effect_type = db.Column(db.String(30), nullable=False)  # damage, defense, current_energy, max_energy, xp_reward, nums_reward
    percent_change = db.Column(db.Float, nullable=False)  # для усиления > 0, для проклятия < 0
    target = db.Column(db.String(20), nullable=True)  # 'self' | 'clan' | 'region'
    duration_minutes = db.Column(db.Integer, nullable=True)  # NULL = неограниченно


class UserShopPurchase(db.Model):
    """Покупка пользователя в лавке (инвентарь)"""
    __tablename__ = 'user_shop_purchase'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    shop_item_id = db.Column(db.Integer, db.ForeignKey('shop_item.id'), nullable=False)
    purchased_at = db.Column(db.DateTime, default=datetime.now)
    used_at = db.Column(db.DateTime, nullable=True)  # когда активирован (пока не используется)
    # Сундук: после открытия фиксируется вариант дропа
    chest_opened_at = db.Column(db.DateTime, nullable=True)
    chest_drop_option_id = db.Column(db.Integer, db.ForeignKey('shop_chest_drop_option.id'), nullable=True)
    # Уровень заточки оружия (0–20), только для покупок снаряжения со слотом weapon
    weapon_enchant_level = db.Column(db.Integer, default=0, nullable=False)
    user = db.relationship('User', backref=db.backref('shop_purchases', lazy=True))
    shop_item = db.relationship('ShopItem', backref=db.backref('purchases', lazy=True))
    chest_drop_option = db.relationship('ShopChestDropOption', foreign_keys=[chest_drop_option_id], lazy=True)


class ShopChestDropOption(db.Model):
    """Вариант дропа для сундука лавки (category=chest)."""
    __tablename__ = 'shop_chest_drop_option'
    id = db.Column(db.Integer, primary_key=True)
    shop_item_id = db.Column(db.Integer, db.ForeignKey('shop_item.id'), nullable=False)
    # Короткое имя для админки / заголовка; может быть пустым, если задано только description
    title = db.Column(db.String(200), nullable=True)
    # Текст для игрока (в т.ч. неигровые призы); при наличии товара-награды можно оставить пустым
    description = db.Column(db.Text, nullable=True)
    chance_tier = db.Column(db.String(20), nullable=False, default=CHEST_DROP_CHANCE_TIER_HIGH)
    max_per_user = db.Column(db.Integer, nullable=False, default=1)
    grant_shop_item_id = db.Column(db.Integer, db.ForeignKey('shop_item.id'), nullable=True)
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    chest_shop_item = db.relationship(
        'ShopItem',
        foreign_keys=[shop_item_id],
        back_populates='chest_drop_options',
    )
    grant_shop_item = db.relationship('ShopItem', foreign_keys=[grant_shop_item_id], lazy=True)


class UserChestDropGrant(db.Model):
    """Факт получения дропа из сундука (для лимита max_per_user), сохраняется после «Использовать»."""
    __tablename__ = 'user_chest_drop_grant'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    drop_option_id = db.Column(db.Integer, db.ForeignKey('shop_chest_drop_option.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    user = db.relationship('User', backref=db.backref('chest_drop_grants', lazy=True))
    drop_option = db.relationship('ShopChestDropOption', lazy=True)


class UserEquipment(db.Model):
    """Надетые предметы снаряжения (постоянные бонусы от купленных товаров категории equipment)."""
    __tablename__ = 'user_equipment'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    purchase_id = db.Column(db.Integer, db.ForeignKey('user_shop_purchase.id'), nullable=False, unique=True)
    slot = db.Column(db.String(20), nullable=False)  # helmet, chest, pants, gloves, boots, weapon_main, weapon_off
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    user = db.relationship('User', backref=db.backref('equipment_rel', lazy=True, cascade='all, delete-orphan'))
    purchase = db.relationship('UserShopPurchase', backref=db.backref('equipment_entry', uselist=False, lazy=True, cascade='all, delete-orphan'))


DEFAULT_TERRITORY_SHOP_ITEM_NAMES = [
    'Приём: крепкий удар',
    'Импульс энергии',
    'Талант чемпиона',
    'Стойка защитника',
    'Чутьё на трофеи',
]


def grant_default_territory_shop_items(user: 'User') -> None:
    """
    Выдать пользователю стартовый набор способностей лавки битвы за территорию.
    Если какие-то покупки уже есть, дубликаты не создаются.
    """
    if not user or not user.id:
        return
    items = (
        ShopItem.query.filter(
            ShopItem.shop_context == SHOP_CONTEXT_TERRITORY,
            ShopItem.name.in_(DEFAULT_TERRITORY_SHOP_ITEM_NAMES),
        ).all()
    )
    if not items:
        return
    existing_ids = {
        p.shop_item_id
        for p in UserShopPurchase.query.filter_by(user_id=user.id).all()
    }
    for item in items:
        if item.id in existing_ids:
            continue
        db.session.add(UserShopPurchase(user_id=user.id, shop_item_id=item.id))

class ActiveItemBuff(db.Model):
    """Активное улучшение от использованного предмета (с длительностью или разовое).
    Один из: user_id (личное), clan_id (на клан), region_index (на область)."""
    __tablename__ = 'active_item_buff'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=True)
    region_index = db.Column(db.Integer, nullable=True)
    shop_item_id = db.Column(db.Integer, db.ForeignKey('shop_item.id'), nullable=False)
    used_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    one_shot = db.Column(db.Boolean, default=False, nullable=False)  # разовое: применить и удалить после одного действия
    user = db.relationship('User', backref=db.backref('active_buffs', lazy=True))
    clan = db.relationship('Clan', backref=db.backref('active_buffs', lazy=True))
    shop_item = db.relationship('ShopItem', backref=db.backref('active_buffs', lazy=True))


class SchedulerInstanceLock(db.Model):
    """Распределённый лок для единственного владельца планировщика задач.
    В таблице всегда максимум одна запись с id=1.
    """
    __tablename__ = 'scheduler_instance_lock'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.String(200), nullable=True, index=True)
    owner_pid = db.Column(db.Integer, nullable=True)
    # Время, до которого лок считается действующим
    expires_at = db.Column(db.DateTime, nullable=True)


def _open_scheduler_lock_session() -> Session:
    """Короткая независимая сессия для лока планировщика.

    Flask-SQLAlchemy после SELECT при старте уже держит autobegin-транзакцию,
    поэтому db.session.begin() падает: "A transaction is already begun on this Session."
    Фоновые джобы APScheduler тоже не должны делить request-session.
    """
    return Session(bind=db.engine)


def _scheduler_try_acquire_lock() -> bool:
    """Пытается захватить лок планировщика для текущего экземпляра.
    Возвращает True, если лок успешно захвачен.
    """
    now = datetime.now()
    expires_new = now + timedelta(seconds=SCHEDULER_LOCK_TTL_SECONDS)
    session = _open_scheduler_lock_session()
    try:
        with session.begin():
            # Берём строку с id=1 под эксклюзивный лок
            lock = (
                session.query(SchedulerInstanceLock)
                .filter_by(id=1)
                .with_for_update(nowait=True)
                .first()
            )
            if lock is None:
                lock = SchedulerInstanceLock(id=1, owner_id=SCHEDULER_INSTANCE_ID, owner_pid=os.getpid(), expires_at=expires_new)
                session.add(lock)
                return True
            # Если владелец живой и срок не истёк — лок занят
            lock_owner_alive = False
            try:
                if lock.owner_pid:
                    # Проверяем, жив ли процесс. На Unix используем os.kill(pid, 0); на Windows — best-effort через OpenProcess.
                    if os.name == 'posix':
                        try:
                            os.kill(lock.owner_pid, 0)
                            lock_owner_alive = True
                        except OSError:
                            lock_owner_alive = False
                    elif os.name == 'nt':
                        try:
                            import ctypes
                            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
                            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(lock.owner_pid))
                            if handle:
                                ctypes.windll.kernel32.CloseHandle(handle)
                                lock_owner_alive = True
                            else:
                                lock_owner_alive = False
                        except Exception:
                            lock_owner_alive = False
            except Exception:
                lock_owner_alive = False

            # Если лок истёк, владелец мёртв или это мы — перехватываем / обновляем
            if (
                lock.owner_id == SCHEDULER_INSTANCE_ID
                or not lock.expires_at
                or lock.expires_at < now
                or not lock_owner_alive
            ):
                lock.owner_id = SCHEDULER_INSTANCE_ID
                lock.owner_pid = os.getpid()
                lock.expires_at = expires_new
                return True
            # Иначе кто-то другой владелец и лок ещё жив
            return False
    except Exception as e:
        logger.error(f'Ошибка при попытке захвата лока планировщика: {e}')
        return False
    finally:
        session.close()


def _scheduler_renew_lock() -> None:
    """Периодически продлевает лок планировщика, если он всё ещё принадлежит нам."""
    now = datetime.now()
    expires_new = now + timedelta(seconds=SCHEDULER_LOCK_TTL_SECONDS)
    try:
        with app.app_context():
            session = _open_scheduler_lock_session()
            try:
                with session.begin():
                    lock = (
                        session.query(SchedulerInstanceLock)
                        .filter_by(id=1)
                        .with_for_update(nowait=True)
                        .first()
                    )
                    if not lock or lock.owner_id != SCHEDULER_INSTANCE_ID:
                        return
                    lock.expires_at = expires_new
                    lock.owner_pid = os.getpid()
            finally:
                session.close()
    except Exception as e:
        logger.error(f'Ошибка продления лока планировщика: {e}')


def _weapon_enchant_level_clamped(level) -> int:
    try:
        return max(0, min(20, int(level or 0)))
    except (TypeError, ValueError):
        return 0


def _weapon_enchant_effective_effect_value(base_val: float, level: int) -> float:
    """Числовой эффект оружия с заточкой: base + level * r * base (см. WEAPON_ENCHANT_STAT_MULT_PER_LEVEL)."""
    b = float(base_val or 0.0)
    lv = _weapon_enchant_level_clamped(level)
    return b + lv * WEAPON_ENCHANT_STAT_MULT_PER_LEVEL * b


def _weapon_enchant_success_chance_before_attempt(current_level: int) -> float:
    """100% при текущей заточке 0…2 (до +3 включительно); при заточке +3 и выше до максимума +20 — 60% за попытку."""
    cur = _weapon_enchant_level_clamped(current_level)
    if cur >= 20:
        return 0.0
    if cur < 3:
        return 1.0
    return 0.6


def _weapon_enchant_overlay_url(level: int):
    lv = _weapon_enchant_level_clamped(level)
    if lv <= 0:
        return None
    return url_for('static', filename=f'item/enchant_panel/enchant_panel_{lv:02d}.png')


def _use_special_shop_item(purchase: 'UserShopPurchase', item: 'ShopItem'):
    """
    Обработка особых предметов лавки (category = special).
    Сейчас поддерживаются:
    - special_type = 'map_clear' — очистка карты битвы за территорию;
    - special_type = 'demogorgons' — призыв армии Демогоргонов.
    """
    special_type = (item.special_type or '').strip().lower()
    if special_type == 'map_clear':
        # Очистка карты: все области становятся нейтральными, сила = 0
        for state in TerritoryRegionState.query.all():
            state.owner_class_id = None
            state.owner_clan_id = None
            state.strength = 0
        # Сам предмет одноразовый — удаляем покупку
        db.session.delete(purchase)
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Карта очищена: все области стали нейтральными.',
        })
    if special_type == 'demogorgons':
        # Лёгкая очистка: деактивируем "зависшие" армии с нулевым здоровьем
        for a in DemogorgonArmy.query.filter(DemogorgonArmy.is_active == True, DemogorgonArmy.health <= 0).all():
            a.is_active = False
        db.session.flush()

        # Нельзя призвать вторую армию, пока активна предыдущая (здоровье > 0)
        active = DemogorgonArmy.query.filter(
            DemogorgonArmy.is_active == True,
            DemogorgonArmy.health > 0
        ).first()
        if active:
            return jsonify({
                'success': False,
                'error': 'Армия Демогorgonов уже бродит по карте.',
            }), 400
        # Выбираем случайную доступную область
        regions = TerritoryRegionConfig.query.order_by(TerritoryRegionConfig.region_index).all()
        if not regions:
            return jsonify({'success': False, 'error': 'Нет областей для призыва армии.'}), 400
        region = random.choice(regions)
        # Случайные нормированные координаты внутри области
        pos_x = random.random()
        pos_y = random.random()
        now = datetime.now()
        move_delay_min = random.randint(DEMOGORGON_MIN_MOVE_MINUTES, DEMOGORGON_MAX_MOVE_MINUTES)
        army = DemogorgonArmy(
            region_index=region.region_index,
            shop_item_id=item.id,
            pos_x=pos_x,
            pos_y=pos_y,
            health=DEMOGORGON_MAX_HEALTH,
            max_health=DEMOGORGON_MAX_HEALTH,
            is_active=True,
            created_at=now,
            last_damage_tick_at=now,
            next_move_at=now + timedelta(minutes=move_delay_min),
        )
        db.session.add(army)
        # Сам предмет одноразовый — удаляем покупку
        db.session.delete(purchase)
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Армия Демогorgonов призвана на карту.',
        })
    # Неизвестный тип особого предмета — просто безопасно удалить покупку
    db.session.delete(purchase)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Предмет использован'})


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

class Class(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    students_balance = db.Column(db.Integer, default=0)
    valera_balance = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.now)
    territory_fill_color = db.Column(db.String(20), nullable=True)
    territory_heraldry_filename = db.Column(db.String(255), nullable=True)
    students = db.relationship('Student', backref='class_obj', lazy=True, cascade='all, delete-orphan')
    student_selections = db.relationship('StudentSelection', backref='class_obj', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'students_balance': self.students_balance,
            'valera_balance': self.valera_balance,
            'total_balance': self.students_balance + self.valera_balance
        }

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=False)
    rating = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    selections = db.relationship('StudentSelection', backref='student', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'class_id': self.class_id,
            'rating': self.rating or 0
        }

class StudentSelection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=False)
    selected_at = db.Column(db.DateTime, default=datetime.now)

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'class_id': self.class_id,
            'selected_at': self.selected_at.isoformat() if self.selected_at else None
        }

class Prize(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    prize_type = db.Column(db.String(20), nullable=False)  # 'valera' или 'students'
    students_change = db.Column(db.Integer, default=0, nullable=False)  # Изменение баланса учащихся
    valera_change = db.Column(db.Integer, default=0, nullable=False)  # Изменение баланса Валеры
    probability = db.Column(db.String(20), default='medium', nullable=False)  # 'high', 'medium', 'low'
    created_at = db.Column(db.DateTime, default=datetime.now)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'prize_type': self.prize_type,
            'students_change': self.students_change,
            'valera_change': self.valera_change,
            'probability': self.probability
        }

class WeeklyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_filename = db.Column(db.String(255), nullable=True)
    correct_answer = db.Column(db.String(200), nullable=False)
    is_active = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    last_updated = db.Column(db.DateTime, default=datetime.now)  # Дата последнего обновления
    
    # Связь с решениями
    solutions = db.relationship('TaskSolution', backref='task', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'image_filename': self.image_filename,
            'correct_answer': self.correct_answer,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None
        }
    
    def is_solved(self):
        """Проверяет, решена ли задача"""
        return TaskSolution.query.filter_by(
            task_id=self.id,
            is_correct=True
        ).first() is not None

class TaskSolution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('weekly_task.id'), nullable=False)
    user_name = db.Column(db.String(100), nullable=False)
    answer = db.Column(db.String(200), nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    solved_at = db.Column(db.DateTime, default=now_utc_plus_3)
    
    def to_dict(self):
        return {
            'id': self.id,
            'task_id': self.task_id,
            'user_name': self.user_name,
            'answer': self.answer,
            'is_correct': self.is_correct,
            'solved_at': self.solved_at.isoformat() if self.solved_at else None
        }

# Модели для рейд босса
class Boss(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    rewards_list = db.Column(db.Text, nullable=True)  # Список наград (текст)
    is_active = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    tasks = db.relationship('BossTask', backref='boss', lazy=True, cascade='all, delete-orphan')
    solutions = db.relationship('BossTaskSolution', backref='boss', lazy=True, cascade='all, delete-orphan')
    drops = db.relationship('BossDrop', backref='boss', lazy=True, cascade='all, delete-orphan')
    drop_rewards = db.relationship('BossDropReward', backref='boss', lazy=True, cascade='all, delete-orphan')
    
    def get_total_health(self) -> int:
        """Суммарное здоровье босса (сумма points всех задач) без загрузки всех задач в память."""
        from sqlalchemy import func
        total = db.session.query(func.sum(BossTask.points)).filter(BossTask.boss_id == self.id).scalar()
        return int(total or 0)

    def to_dict(self):
        total_health = self.get_total_health()
        return {
            'id': self.id,
            'name': self.name,
            'rewards_list': self.rewards_list,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'total_health': total_health,
            'current_health': self.get_current_health(total_health=total_health)
        }
    
    def get_current_health(self, total_health: int | None = None) -> int:
        """Возвращает текущее здоровье босса (сумма очков всех задач минус нанесенный урон)"""
        from sqlalchemy import func
        if total_health is None:
            total_health = self.get_total_health()
        # Вычисляем суммарный урон из правильно решенных задач
        damage_dealt = db.session.query(func.sum(BossTask.points)).join(
            BossTaskSolution, BossTaskSolution.task_id == BossTask.id
        ).filter(
            BossTaskSolution.boss_id == self.id,
            BossTaskSolution.is_correct == True
        ).scalar() or 0
        return int(max(0, int(total_health) - int(damage_dealt or 0)))

class BossTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    boss_id = db.Column(db.Integer, db.ForeignKey('boss.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_filename = db.Column(db.String(255), nullable=True)
    correct_answer = db.Column(db.String(200), nullable=False)
    points = db.Column(db.Integer, nullable=False, default=0)  # Стоимость в баллах (урон)
    created_at = db.Column(db.DateTime, default=datetime.now)

    # Индексы для оптимизации частых запросов
    __table_args__ = (
        Index('idx_boss_task_boss_id', 'boss_id'),
    )
    
    solutions = db.relationship('BossTaskSolution', backref='task', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self, is_solved_override: bool | None = None):
        """
        Возвращает dict для фронта/админки.
        is_solved_override: если передан, не делаем дополнительный запрос к BossTaskSolution.
        """
        return {
            'id': self.id,
            'boss_id': self.boss_id,
            'title': self.title,
            'description': self.description,
            'image_filename': self.image_filename,
            'correct_answer': self.correct_answer,
            'points': self.points,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_solved': bool(is_solved_override) if is_solved_override is not None else self.is_solved()
        }
    
    def is_solved(self):
        """Проверяет, решена ли задача правильно"""
        return BossTaskSolution.query.filter_by(
            task_id=self.id,
            is_correct=True
        ).first() is not None

class BossTaskSolution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    boss_id = db.Column(db.Integer, db.ForeignKey('boss.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('boss_task.id'), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=False)
    user_name = db.Column(db.String(100), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('boss_user.id'), nullable=True)  # Связь с пользователем
    answer = db.Column(db.String(200), nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    solved_at = db.Column(db.DateTime, default=now_utc_plus_3)
    
    # Индексы для оптимизации запросов
    __table_args__ = (
        Index('idx_boss_task_solution_boss_id', 'boss_id'),
        Index('idx_boss_task_solution_task_id', 'task_id'),
        Index('idx_boss_task_solution_user_id', 'user_id'),
        Index('idx_boss_task_solution_is_correct', 'is_correct'),
        Index('idx_boss_task_solution_boss_task_correct', 'boss_id', 'task_id', 'is_correct'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'boss_id': self.boss_id,
            'task_id': self.task_id,
            'class_id': self.class_id,
            'user_name': self.user_name,
            'user_id': self.user_id,
            'answer': self.answer,
            'is_correct': self.is_correct,
            'solved_at': self.solved_at.isoformat() if self.solved_at else None
        }

class BossUser(db.Model):
    """Пользователь босса (сохраненные имена)"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)  # Фамилия и Имя
    created_at = db.Column(db.DateTime, default=datetime.now)
    
    # Связи
    solutions = db.relationship('BossTaskSolution', backref='user', lazy=True)
    drop_rewards = db.relationship('BossDropReward', backref='user', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class BossDrop(db.Model):
    """Дроп босса"""
    id = db.Column(db.Integer, primary_key=True)
    boss_id = db.Column(db.Integer, db.ForeignKey('boss.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)  # Название дропа
    probability = db.Column(db.String(20), nullable=False)  # 'high', 'medium', 'very_low'
    # Максимальное количество этого дропа для одного пользователя (BossUser.id).
    # None/NULL = без ограничений.
    max_per_user = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    
    # Связи
    rewards = db.relationship('BossDropReward', backref='drop', lazy=True)
    
    # Индексы для оптимизации запросов
    __table_args__ = (
        Index('idx_boss_drop_boss_id', 'boss_id'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'boss_id': self.boss_id,
            'name': self.name,
            'probability': self.probability,
            'max_per_user': self.max_per_user,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def get_probability_value(self):
        """Возвращает числовое значение вероятности для расчета"""
        if self.probability == 'high':
            return 0.3  # 30%
        elif self.probability == 'medium':
            return 0.15  # 15%
        elif self.probability == 'very_low':
            return 0.05  # 5%
        return 0.1  # По умолчанию 10%

class BossDropReward(db.Model):
    """Выпавший дроп пользователю"""
    id = db.Column(db.Integer, primary_key=True)
    boss_id = db.Column(db.Integer, db.ForeignKey('boss.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('boss_user.id'), nullable=False)
    drop_id = db.Column(db.Integer, db.ForeignKey('boss_drop.id'), nullable=False)
    # Эти поля нужны, чтобы в админке показать, каким классом пользователь отвечал
    # в момент получения дропа (и при необходимости связать выдачу с задачей).
    task_id = db.Column(db.Integer, db.ForeignKey('boss_task.id'), nullable=True)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=True)
    received_at = db.Column(db.DateTime, default=datetime.now)

    task = db.relationship('BossTask', foreign_keys=[task_id], lazy=True)
    class_obj = db.relationship('Class', foreign_keys=[class_id], lazy=True)
    
    __table_args__ = (
        Index('idx_boss_drop_reward_boss_id', 'boss_id'),
        Index('idx_boss_drop_reward_user_id', 'user_id'),
        Index('idx_boss_drop_reward_drop_id', 'drop_id'),
        Index('idx_boss_drop_reward_boss_user', 'boss_id', 'user_id'),
        Index('idx_boss_drop_reward_received_at', 'received_at'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'boss_id': self.boss_id,
            'user_id': self.user_id,
            'drop_id': self.drop_id,
            'task_id': self.task_id,
            'class_id': self.class_id,
            'class_name': self.class_obj.name if self.class_obj else None,
            'user_name': self.user.name if self.user else '',
            'drop_name': self.drop.name if self.drop else '',
            'received_at': self.received_at.isoformat() if self.received_at else None
        }


# Генератор заданий для битвы за территорию (название; логика генерации — позже)
class TaskGenerator(db.Model):
    __tablename__ = 'task_generator'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)


# Битва за территорию: настройки областей (название, описание, заблокирована ли, генератор заданий)
class TerritoryRegionConfig(db.Model):
    __tablename__ = 'territory_region_config'
    id = db.Column(db.Integer, primary_key=True)
    region_index = db.Column(db.Integer, unique=True, nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)  # подсказка при наведении на название области
    is_locked = db.Column(db.Boolean, default=False, nullable=False)
    task_generator_id = db.Column(db.Integer, db.ForeignKey('task_generator.id'), nullable=True)
    task_generator = db.relationship('TaskGenerator', foreign_keys=[task_generator_id], lazy=True)


# Битва за территорию: состояние области (владелец, сила)
class TerritoryRegionState(db.Model):
    __tablename__ = 'territory_region_state'
    id = db.Column(db.Integer, primary_key=True)
    region_index = db.Column(db.Integer, unique=True, nullable=False)
    owner_class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=True)
    owner_clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=True)
    strength = db.Column(db.Integer, default=0, nullable=False)
    owner_class = db.relationship('Class', foreign_keys=[owner_class_id], lazy=True)
    owner_clan = db.relationship('Clan', foreign_keys=[owner_clan_id], lazy=True)
    __table_args__ = (
        Index('idx_territory_region_state_region', 'region_index'),
        Index('idx_territory_region_state_owner', 'owner_class_id'),
        Index('idx_territory_region_state_owner_clan', 'owner_clan_id'),
    )


class DemogorgonArmy(db.Model):
    """Армия Демогоргонов, призванная особым предметом.
    В каждый момент времени активна максимум одна запись.
    """
    __tablename__ = 'demogorgon_army'
    id = db.Column(db.Integer, primary_key=True)
    region_index = db.Column(db.Integer, nullable=False)
    # ID предмета-источника (товар лавки), чтобы использовать ту же иконку
    shop_item_id = db.Column(db.Integer, db.ForeignKey('shop_item.id'), nullable=True)
    # Нормированные координаты внутри области (0..1), для позиционирования иконки на карте
    pos_x = db.Column(db.Float, nullable=False, default=0.5)
    pos_y = db.Column(db.Float, nullable=False, default=0.5)
    health = db.Column(db.Integer, nullable=False, default=10000)
    max_health = db.Column(db.Integer, nullable=False, default=10000)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    last_damage_tick_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    next_move_at = db.Column(db.DateTime, nullable=True)

    shop_item = db.relationship('ShopItem', backref=db.backref('demogorgon_armies', lazy=True))


class DemogorgonDamage(db.Model):
    """Суммарный урон по армии Демогоргонов по кланам."""
    __tablename__ = 'demogorgon_damage'
    id = db.Column(db.Integer, primary_key=True)
    army_id = db.Column(db.Integer, db.ForeignKey('demogorgon_army.id'), nullable=False)
    clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=False)
    total_damage = db.Column(db.Integer, nullable=False, default=0)

    army = db.relationship('DemogorgonArmy', backref=db.backref('damage_rows', lazy=True, cascade='all, delete-orphan'))
    clan = db.relationship('Clan', backref=db.backref('demogorgon_damage_rows', lazy=True, cascade='all, delete-orphan'))


# Битва за территорию: сооружение на области (одно на область; привязано к области, доход — лидеру клана-владельца)
TERRITORY_STRUCTURE_VILLAGE = 'village'
TERRITORY_STRUCTURE_FORTRESS = 'fortress'
TERRITORY_STRUCTURE_CASTLE = 'castle'
TERRITORY_STRUCTURE_TYPES = (TERRITORY_STRUCTURE_VILLAGE, TERRITORY_STRUCTURE_FORTRESS, TERRITORY_STRUCTURE_CASTLE)
TERRITORY_STRUCTURE_BUILD_COST = {TERRITORY_STRUCTURE_VILLAGE: 4000, TERRITORY_STRUCTURE_FORTRESS: 8000, TERRITORY_STRUCTURE_CASTLE: 14000}
TERRITORY_STRUCTURE_PAYOUT_AMOUNT = {TERRITORY_STRUCTURE_VILLAGE: 450, TERRITORY_STRUCTURE_FORTRESS: 700, TERRITORY_STRUCTURE_CASTLE: 1000}
# Интервал начисления дохода с сооружений — ровно 2 часа
TERRITORY_STRUCTURE_PAYOUT_INTERVAL_HOURS = 2
# Боевой эффект сооружения на области: атакующие по прочности бьют слабее; защитники усиливают область сильнее.
TERRITORY_STRUCTURE_ATTACK_DAMAGE_MULT = {
    TERRITORY_STRUCTURE_VILLAGE: 1.0,
    TERRITORY_STRUCTURE_FORTRESS: 0.9,  # на 10% меньше урона по прочности
    TERRITORY_STRUCTURE_CASTLE: 0.8,   # на 20% меньше
}
TERRITORY_STRUCTURE_DEFENSE_POWER_MULT = {
    TERRITORY_STRUCTURE_VILLAGE: 1.0,
    TERRITORY_STRUCTURE_FORTRESS: 1.1,  # на 10% больше очков защиты (прочность + влияние)
    TERRITORY_STRUCTURE_CASTLE: 1.2,   # на 20% больше
}


def _structure_combat_multipliers_for_region(region_index):
    """Множители (урон атакующего по области, сила защитника) с учётом сооружения на клетке region_index."""
    struct = TerritoryRegionStructure.query.filter_by(region_index=region_index).first()
    if not struct:
        return (1.0, 1.0)
    st = struct.structure_type
    return (
        float(TERRITORY_STRUCTURE_ATTACK_DAMAGE_MULT.get(st, 1.0)),
        float(TERRITORY_STRUCTURE_DEFENSE_POWER_MULT.get(st, 1.0)),
    )


class TerritoryRegionStructure(db.Model):
    __tablename__ = 'territory_region_structure'
    id = db.Column(db.Integer, primary_key=True)
    region_index = db.Column(db.Integer, unique=True, nullable=False)
    structure_type = db.Column(db.String(20), nullable=False)  # village | fortress | castle
    last_payout_at = db.Column(db.DateTime, nullable=True)  # время последнего начисления; при постройке = now


# Битва за территорию: метка клана на карте (нападение/защита) — только одна на клан, выставляет создатель
class ClanTerritoryMarker(db.Model):
    __tablename__ = 'clan_territory_marker'
    id = db.Column(db.Integer, primary_key=True)
    clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=False, unique=True)
    region_index = db.Column(db.Integer, nullable=False)
    marker_type = db.Column(db.String(20), nullable=False)  # 'attack' | 'defend'
    clan = db.relationship('Clan', foreign_keys=[clan_id], backref=db.backref('territory_marker', uselist=False))


# Битва за территорию: общие настройки (регистрация участников, захват областей)
class TerritoryBattleSetting(db.Model):
    __tablename__ = 'territory_battle_setting'
    id = db.Column(db.Integer, primary_key=True)
    registration_enabled = db.Column(db.Boolean, default=True, nullable=False)
    capture_enabled = db.Column(db.Boolean, default=True, nullable=False)
    capture_start_time = db.Column(db.DateTime, nullable=True)
    capture_end_time = db.Column(db.DateTime, nullable=True)


class GameUpdate(db.Model):
    """Запись об обновлении игры (добавляет администратор в разделе битвы за территорию)."""
    __tablename__ = 'game_update'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    content = db.Column(db.Text, nullable=False)
    show_on_main = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)


class TerritoryWorldEvent(db.Model):
    """Мировое событие на карте битвы за территорию."""
    __tablename__ = 'territory_world_event'
    id = db.Column(db.Integer, primary_key=True)
    slot_key = db.Column(db.String(40), unique=True, nullable=False)
    severity = db.Column(db.String(16), nullable=False)  # minor | major
    event_type = db.Column(db.String(40), nullable=False)
    tone = db.Column(db.String(16), nullable=False, default='mixed')  # negative | positive | mixed
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    payload_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    __table_args__ = (
        Index('idx_territory_world_event_created', 'created_at'),
        Index('idx_territory_world_event_severity', 'severity'),
    )


class TerritoryWorldEffect(db.Model):
    """Временный эффект мирового события (модификаторы боя/наград)."""
    __tablename__ = 'territory_world_effect'
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('territory_world_event.id'), nullable=False)
    effect_type = db.Column(db.String(40), nullable=False)
    target_region_index = db.Column(db.Integer, nullable=True)
    target_clan_id = db.Column(db.Integer, db.ForeignKey('clan.id'), nullable=True)
    value = db.Column(db.Float, nullable=False, default=0.0)
    expires_at = db.Column(db.DateTime, nullable=False)
    event = db.relationship('TerritoryWorldEvent', backref=db.backref('effects', lazy=True, cascade='all, delete-orphan'))
    __table_args__ = (
        Index('idx_territory_world_effect_expires', 'expires_at'),
        Index('idx_territory_world_effect_event', 'event_id'),
    )


# Кэш настроек битвы за территорию (снижает нагрузку на БД при пиковой посещаемости)
_territory_registration_cache = None  # (value, timestamp)
_territory_capture_cache = None      # ((capture_enabled, start, end), timestamp)


def _invalidate_territory_settings_cache():
    """Сбросить кэш настроек битвы (вызывать при сохранении настроек в админке)."""
    global _territory_registration_cache, _territory_capture_cache
    _territory_registration_cache = None
    _territory_capture_cache = None


def _check_achievements(user_id):
    """Синхронизировать счётчики и разблокировать достижения (без commit)."""
    from achievements import sync_user_achievement_counters, check_and_unlock_achievements
    sync_user_achievement_counters(user_id)
    return check_and_unlock_achievements(user_id)


def get_territory_registration_enabled():
    """Проверить, включена ли регистрация участников в битве за территорию."""
    cache_ttl = app.config.get('TERRITORY_SETTINGS_CACHE_SECONDS', 60)
    now = datetime.now().timestamp()
    global _territory_registration_cache
    if _territory_registration_cache is not None:
        val, ts = _territory_registration_cache
        if now - ts < cache_ttl:
            return val
    s = TerritoryBattleSetting.query.first()
    if not s:
        s = TerritoryBattleSetting(registration_enabled=True)
        db.session.add(s)
        db.session.commit()
    result = s.registration_enabled
    _territory_registration_cache = (result, now)
    return result


def get_territory_capture_settings():
    """Вернуть (capture_enabled, capture_start_time, capture_end_time). datetime — или None."""
    cache_ttl = app.config.get('TERRITORY_SETTINGS_CACHE_SECONDS', 60)
    now = datetime.now().timestamp()
    global _territory_capture_cache
    if _territory_capture_cache is not None:
        val, ts = _territory_capture_cache
        if now - ts < cache_ttl:
            return val
    s = TerritoryBattleSetting.query.first()
    if not s:
        s = TerritoryBattleSetting(registration_enabled=True)
        db.session.add(s)
        db.session.commit()
    result = (
        getattr(s, 'capture_enabled', True),
        getattr(s, 'capture_start_time', None),
        getattr(s, 'capture_end_time', None)
    )
    _territory_capture_cache = (result, now)
    return result


def process_territory_structure_payouts(clan_id):
    """Начислить Нумы лидеру клана за все области с сооружениями. Начисление — каждые 2 часа (интервал TERRITORY_STRUCTURE_PAYOUT_INTERVAL_HOURS). Вызывать при загрузке страницы битвы."""
    interval_hours = TERRITORY_STRUCTURE_PAYOUT_INTERVAL_HOURS  # 2 часа
    if not clan_id:
        return
    clan = Clan.query.get(clan_id)
    if not clan or not clan.owner_id:
        return
    owner_user = User.query.get(clan.owner_id)
    if not owner_user:
        return
    regions_owned = TerritoryRegionState.query.filter_by(owner_clan_id=clan_id).all()
    now = datetime.now()
    for state in regions_owned:
        struct = TerritoryRegionStructure.query.filter_by(region_index=state.region_index).first()
        if not struct or struct.structure_type not in TERRITORY_STRUCTURE_PAYOUT_AMOUNT:
            continue
        last = struct.last_payout_at or now
        elapsed_h = (now - last).total_seconds() / 3600.0
        # Количество полных интервалов по 2 часа
        intervals = int(elapsed_h // interval_hours)
        if intervals <= 0:
            continue
        amount = TERRITORY_STRUCTURE_PAYOUT_AMOUNT[struct.structure_type] * intervals
        owner_user.nums_balance = (owner_user.nums_balance or 0) + amount
        struct.last_payout_at = last + timedelta(hours=intervals * interval_hours)
    db.session.commit()


# Декоратор для проверки прав администратора
def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('Доступ запрещен. Требуются права администратора.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Функции валидации
def validate_user_name(name):
    """
    Валидация имени пользователя
    Возвращает (is_valid, error_message)
    """
    if not name or not name.strip():
        return False, 'Имя не может быть пустым'
    
    name = name.strip()
    
    if len(name) < MIN_USER_NAME_LENGTH:
        return False, f'Имя должно содержать минимум {MIN_USER_NAME_LENGTH} символа'
    
    if len(name) > MAX_USER_NAME_LENGTH:
        return False, f'Имя не может быть длиннее {MAX_USER_NAME_LENGTH} символов'
    
    # Проверка на опасные символы (XSS защита)
    dangerous_patterns = ['<', '>', '&', '"', "'", '/', '\\', 'javascript:', 'onerror=', 'onclick=']
    for pattern in dangerous_patterns:
        if pattern.lower() in name.lower():
            return False, 'Имя содержит недопустимые символы'
    
    # Разрешаем только буквы, цифры, пробелы, дефисы и точки
    if not re.match(r'^[а-яА-ЯёЁa-zA-Z0-9\s\-\.]+$', name):
        return False, 'Имя может содержать только буквы, цифры, пробелы, дефисы и точки'
    
    return True, None

def validate_user_id(user_id):
    """
    Валидация и проверка существования user_id
    Возвращает (is_valid, user_object, error_message)
    """
    if user_id is None:
        return False, None, 'ID пользователя не указан'
    
    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        return False, None, 'Неверный формат ID пользователя'
    
    user = BossUser.query.get(user_id)
    if not user:
        return False, None, 'Пользователь не найден'
    
    return True, user, None

def process_drop_reward(boss_id, user_id, task_id, class_id=None, allow_multiple_drops_per_task=False):
    """
    Обрабатывает выпадение дропа при правильном ответе
    Возвращает (drop_reward_object, error_message)
    Использует транзакции для атомарности
    
    Args:
        boss_id: ID босса
        user_id: ID пользователя
        task_id: ID задачи
        allow_multiple_drops_per_task: Если False, пользователь может получить дроп только один раз за задачу
    """
    try:
        # Проверяем существование пользователя
        is_valid, user, error = validate_user_id(user_id)
        if not is_valid:
            return None, error
        
        # Получаем все дропы для этого босса
        drops = BossDrop.query.filter_by(boss_id=boss_id).all()
        if not drops:
            return None, None  # Нет дропов - это нормально

        # Учитываем лимит max_per_user для конкретного пользователя (по BossUser.id)
        # Если лимит достигнут — исключаем этот дроп из выбора.
        from sqlalchemy import func
        existing_counts = dict(
            db.session.query(BossDropReward.drop_id, func.count(BossDropReward.id))
            .filter(
                BossDropReward.boss_id == boss_id,
                BossDropReward.user_id == user_id
            )
            .group_by(BossDropReward.drop_id)
            .all()
        )

        eligible_drops = []
        for drop in drops:
            max_per_user = getattr(drop, 'max_per_user', None)
            if max_per_user is not None and max_per_user > 0:
                if existing_counts.get(drop.id, 0) >= max_per_user:
                    continue
            eligible_drops.append(drop)

        if not eligible_drops:
            logger.info(f"Нет доступных дропов для user_id={user_id} (все упёрлись в лимит max_per_user)")
            return None, None
        
        # Проверяем, не получил ли уже пользователь дроп за эту задачу
        if not allow_multiple_drops_per_task:
            # Проверяем напрямую по BossDropReward.task_id (логика "один дроп за одну задачу")
            existing_reward = BossDropReward.query.filter_by(
                boss_id=boss_id,
                user_id=user_id,
                task_id=task_id
            ).first()
            
            if existing_reward:
                logger.info(f"Пользователь {user_id} уже получил дроп за задачу {task_id}")
                return None, None  # Уже получил дроп за эту задачу
        
        # Сначала проверяем, выпал ли вообще шанс на дроп (20% вероятность)
        drop_chance = random.random()
        if drop_chance > 0.2:  # 20% вероятность получить дроп
            logger.info(f"Дроп не выпал: drop_chance={drop_chance:.3f} > 0.2 (пользователь {user_id}, задача {task_id})")
            return None, None  # Дроп не выпал
        
        logger.info(f"Дроп выпал! drop_chance={drop_chance:.3f} <= 0.2 (пользователь {user_id}, задача {task_id})")
        
        # Если шанс выпал, выбираем конкретный дроп с учетом их вероятностей
        # Всегда нормализуем вероятности для корректного расчета
        total_probability = sum(drop.get_probability_value() for drop in eligible_drops)
        
        if total_probability <= 0:
            return None, None
        
        # Нормализуем вероятности (сумма должна быть = 1.0)
        rand_value = random.random()
        cumulative = 0
        selected_drop = None
        
        for drop in eligible_drops:
            # Нормализуем вероятность каждого дропа
            prob = drop.get_probability_value() / total_probability
            cumulative += prob
            if rand_value <= cumulative:
                selected_drop = drop
                break
        
        # Если дроп выпал, сохраняем его в транзакции
        if selected_drop:
            try:
                # Доп. проверка лимита перед сохранением (защита от параллельных выдач)
                max_per_user = getattr(selected_drop, 'max_per_user', None)
                if max_per_user is not None and max_per_user > 0:
                    current_count = BossDropReward.query.filter_by(
                        boss_id=boss_id,
                        user_id=user_id,
                        drop_id=selected_drop.id
                    ).count()
                    if current_count >= max_per_user:
                        logger.info(
                            f"Лимит дропа достигнут: user_id={user_id}, drop_id={selected_drop.id}, "
                            f"count={current_count}, max_per_user={max_per_user}"
                        )
                        return None, None

                # Дополнительная проверка на дубликаты перед сохранением
                # (защита от race condition)
                duplicate_check = BossDropReward.query.filter_by(
                    boss_id=boss_id,
                    user_id=user_id,
                    task_id=task_id
                ).first()
                
                if duplicate_check and not allow_multiple_drops_per_task:
                    logger.info(f"Дроп уже был выдан пользователю {user_id} за задачу {task_id} (race condition)")
                    return None, None
                
                drop_reward = BossDropReward(
                    boss_id=boss_id,
                    user_id=user_id,
                    drop_id=selected_drop.id,
                    task_id=task_id,
                    class_id=class_id
                )
                db.session.add(drop_reward)
                db.session.commit()
                
                logger.info(f"Дроп выпал: user_id={user_id}, drop_id={selected_drop.id}, boss_id={boss_id}, task_id={task_id}")
                return drop_reward, None
            except IntegrityError as e:
                db.session.rollback()
                logger.error(f"Ошибка целостности при сохранении дропа: {e}")
                # Возможно, дроп уже был сохранен параллельно
                return None, None
            except Exception as e:
                db.session.rollback()
                logger.error(f"Неожиданная ошибка при сохранении дропа: {e}")
                return None, 'Ошибка при сохранении дропа'
        
        return None, None  # Дроп не выпал - это нормально
        
    except Exception as e:
        logger.error(f"Ошибка при обработке дропа: {e}")
        db.session.rollback()
        return None, 'Ошибка при обработке дропа'

# Функция для проверки расширения файла
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Функция обновления задачи недели
def update_weekly_task():
    """Обновляет задачу недели, выбирая случайную из нерешенных задач"""
    with app.app_context():
        try:
            # Получаем все задачи, которые еще не решены
            all_tasks = WeeklyTask.query.all()
            if not all_tasks:
                print("Нет задач для обновления")
                return
            
            unsolved_tasks = [task for task in all_tasks if not task.is_solved()]
            
            if not unsolved_tasks:
                # Если все задачи решены, активируем первую задачу
                print("Все задачи решены. Активирую первую задачу.")
                first_task = all_tasks[0]
                WeeklyTask.query.update({WeeklyTask.is_active: False})
                first_task.is_active = True
                first_task.last_updated = datetime.now()
                db.session.commit()
                print(f"Задача недели обновлена (все задачи решены): {first_task.title}")
                return
            
            # Выбираем случайную задачу из нерешенных
            new_task = random.choice(unsolved_tasks)
            
            # Деактивируем все задачи
            WeeklyTask.query.update({WeeklyTask.is_active: False})
            
            # Активируем новую задачу
            new_task.is_active = True
            new_task.last_updated = datetime.now()
            
            db.session.commit()
            print(f"Задача недели обновлена: {new_task.title}")
        except Exception as e:
            db.session.rollback()
            print(f"Ошибка при обновлении задачи недели: {e}")

# Функция для получения следующего воскресенья в 09:00
def get_next_sunday_9am():
    """Возвращает datetime следующего воскресенья в 09:00"""
    now = datetime.now()
    # Воскресенье = 6 (0 = понедельник, 6 = воскресенье)
    days_until_sunday = (6 - now.weekday()) % 7
    
    # Если сегодня воскресенье
    if days_until_sunday == 0:
        # Проверяем, прошло ли уже 09:00
        target_time = now.replace(hour=9, minute=0, second=0, microsecond=0)
        if now >= target_time:
            # Если уже прошло 09:00, берем следующее воскресенье
            days_until_sunday = 7
    
    next_sunday = now.replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=days_until_sunday)
    return next_sunday


def ensure_database_tables():
    """Создаёт все таблицы из моделей SQLAlchemy, если их ещё нет в БД."""
    from sqlalchemy import inspect

    inspector = inspect(db.engine)
    if db.engine.dialect.name == 'postgresql':
        before = set(inspector.get_table_names(schema='public'))
    else:
        before = set(inspector.get_table_names())
    db.create_all()
    if db.engine.dialect.name == 'postgresql':
        after = set(inspector.get_table_names(schema='public'))
    else:
        after = set(inspector.get_table_names())
    created = sorted(after - before)
    if created:
        print(f"Созданы таблицы: {', '.join(created)}")
    fix_postgresql_sequences()


def _pg_quote_table(table_name):
    """Экранирование имени таблицы для SQL (зарезервированное user)."""
    if table_name == 'user':
        return '"user"'
    return table_name


def fix_postgresql_sequences():
    """Синхронизирует serial/identity sequences PostgreSQL с фактическим MAX(id).

    Нужно после импорта данных или миграции с SQLite, иначе INSERT падает с user_pkey duplicate.
    """
    if db.engine.dialect.name != 'postgresql':
        return
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)
    table_names = set(inspector.get_table_names(schema='public'))
    fixed = []
    # sorted_tables предупреждает из-за взаимных FK clan.owner_id ↔ user.clan_id
    for table in db.metadata.tables.values():
        if table.name not in table_names:
            continue
        pk_cols = list(table.primary_key.columns)
        if len(pk_cols) != 1 or pk_cols[0].name != 'id':
            continue
        qt = _pg_quote_table(table.name)
        try:
            with db.engine.begin() as conn:
                seq = conn.execute(
                    text('SELECT pg_get_serial_sequence(:tbl, :col)'),
                    {'tbl': table.name, 'col': 'id'},
                ).scalar()
                if not seq:
                    continue
                conn.execute(
                    text(
                        f'SELECT setval('
                        f"pg_get_serial_sequence(:tbl, 'id'), "
                        f'COALESCE((SELECT MAX(id) FROM {qt}), 0) + 1, '
                        f'false)'
                    ),
                    {'tbl': table.name},
                )
            fixed.append(table.name)
        except Exception as e:
            print(f'Не удалось синхронизировать sequence для {table.name}: {e}')
    if fixed:
        print(f'Синхронизированы PostgreSQL sequences: {", ".join(fixed)}')


def _get_active_demogorgon() -> DemogorgonArmy | None:
    return DemogorgonArmy.query.filter_by(is_active=True).first()


def _demogorgon_finish(army: DemogorgonArmy) -> None:
    """Завершение жизни армии Демогоргонов: определение победителя и выдача награды.
    Вызывать только когда army.health <= 0 и army.is_active.
    """
    if not army or not army.is_active:
        return
    top_row = (
        DemogorgonDamage.query.filter_by(army_id=army.id)
        .order_by(DemogorgonDamage.total_damage.desc())
        .first()
    )
    if top_row and top_row.clan_id:
        clan = Clan.query.get(top_row.clan_id)
        if clan and clan.owner_id:
            leader = User.query.get(clan.owner_id)
            if leader:
                leader.nums_balance = (leader.nums_balance or 0) + DEMOGORGON_REWARD_NUMS
    army.is_active = False


def _territory_world_events_tick():
    """Фоновая проверка слотов мировых событий карты."""
    if not has_app_context():
        with app.app_context():
            return _territory_world_events_tick()
    try:
        from territory_events import maybe_generate_world_events
        maybe_generate_world_events()
    except Exception:
        db.session.rollback()
        logger.exception('Не удалось выполнить тик мировых событий')


def _demogorgon_tick():
    """Фоновая логика Демогоргонов: поедание силы областей, перемещение, завершение."""
    # APScheduler вызывает задачу вне HTTP-запроса, без контекста Flask.
    # Из маршрута контекст уже есть: вложенный app_context() закрыл бы сессию запроса.
    if not has_app_context():
        with app.app_context():
            return _demogorgon_tick()
    army = _get_active_demogorgon()
    if not army:
        return
    now = datetime.now()
    try:
        current_region_strength = None
        all_regions_zero = False

        if (now - (army.last_damage_tick_at or army.created_at)).total_seconds() >= DEMOGORGON_DAMAGE_TICK_SECONDS:
            state = TerritoryRegionState.query.filter_by(region_index=army.region_index).first()
            if state:
                state.strength = max(0, int(state.strength or 0) - DEMOGORGON_DAMAGE_PER_TICK)
                current_region_strength = int(state.strength or 0)
            army.last_damage_tick_at = now

        def _choose_next_region_prefer_strongest(current_region_index: int | None) -> int | None:
            states = TerritoryRegionState.query.order_by(TerritoryRegionState.region_index).all()
            if not states:
                return None
            positives = [s for s in states if int(s.strength or 0) > 0]
            if not positives:
                return None
            max_strength = max(int(s.strength or 0) for s in positives)
            candidates = [s for s in positives if int(s.strength or 0) == max_strength]
            if current_region_index is not None and len(candidates) > 1:
                non_current = [s for s in candidates if s.region_index != current_region_index]
                if non_current:
                    candidates = non_current
            target_state = random.choice(candidates)
            return target_state.region_index

        if current_region_strength == 0 and army.is_active:
            states = TerritoryRegionState.query.order_by(TerritoryRegionState.region_index).all()
            if states:
                positives = [s for s in states if int(s.strength or 0) > 0]
                if not positives:
                    all_regions_zero = True
                else:
                    next_idx = _choose_next_region_prefer_strongest(army.region_index)
                    if next_idx is not None:
                        army.region_index = next_idx
                        army.pos_x = random.random()
                        army.pos_y = random.random()
                        delay_min = random.randint(DEMOGORGON_MIN_MOVE_MINUTES, DEMOGORGON_MAX_MOVE_MINUTES)
                        army.next_move_at = now + timedelta(minutes=delay_min)

        if army.next_move_at and now >= army.next_move_at and army.is_active and not all_regions_zero:
            next_idx = _choose_next_region_prefer_strongest(army.region_index)
            if next_idx is not None:
                army.region_index = next_idx
                army.pos_x = random.random()
                army.pos_y = random.random()
            delay_min = random.randint(DEMOGORGON_MIN_MOVE_MINUTES, DEMOGORGON_MAX_MOVE_MINUTES)
            army.next_move_at = now + timedelta(minutes=delay_min)

        if all_regions_zero and army.is_active:
            army.is_active = False

        if army.health <= 0 and army.is_active:
            _demogorgon_finish(army)
        db.session.commit()
    except Exception as e:
        logger.error(f'Ошибка в тике Демогоргон-армии: {e}')
        db.session.rollback()


# Создание таблиц и инициализация при первом старте
with app.app_context():
    ensure_database_tables()
    is_pg = db.engine.dialect.name == 'postgresql'
    _datetime_type = 'TIMESTAMP' if is_pg else 'DATETIME'
    _bool_true = 'TRUE' if is_pg else '1'
    _bool_false = 'FALSE' if is_pg else '0'

    # Миграция: добавление новых колонок в таблицу Prize, если их нет
    try:
        from sqlalchemy import inspect, text

        inspector = inspect(db.engine)
        
        # Проверяем, существует ли таблица prize
        if 'prize' in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns('prize')]
            
            with db.engine.begin() as conn:
                if 'students_change' not in columns:
                    conn.execute(text('ALTER TABLE prize ADD COLUMN students_change INTEGER DEFAULT 0'))
                    print("Добавлена колонка students_change в таблицу prize")
                
                if 'valera_change' not in columns:
                    conn.execute(text('ALTER TABLE prize ADD COLUMN valera_change INTEGER DEFAULT 0'))
                    print("Добавлена колонка valera_change в таблицу prize")
                
                if 'probability' not in columns:
                    conn.execute(text("ALTER TABLE prize ADD COLUMN probability VARCHAR(20) DEFAULT 'medium'"))
                    print("Добавлена колонка probability в таблицу prize")
    except Exception as e:
        print(f"Ошибка при миграции таблицы prize: {e}")
        # Если таблица не существует, db.create_all() создаст её с нужными колонками
    
    # Миграция: добавление колонки rating в таблицу student, если её нет
    try:
        from sqlalchemy import inspect, text
        
        inspector = inspect(db.engine)
        if 'student' in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns('student')]
            if 'rating' not in columns:
                with db.engine.begin() as conn:
                    conn.execute(text('ALTER TABLE student ADD COLUMN rating INTEGER DEFAULT 0'))
                    print("Добавлена колонка rating в таблицу student")
    except Exception as e:
        print(f"Ошибка при миграции таблицы student (rating): {e}")
    
    # Миграция: добавление таблиц для задач недели
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        if 'weekly_task' not in tables or 'task_solution' not in tables:
            db.create_all()
            print("Созданы таблицы для задач недели")
        else:
            # Проверяем наличие колонки last_updated
            if 'weekly_task' in tables:
                columns = [col['name'] for col in inspector.get_columns('weekly_task')]
                if 'last_updated' not in columns:
                    with db.engine.begin() as conn:
                        conn.execute(text(f'ALTER TABLE weekly_task ADD COLUMN last_updated {_datetime_type}'))
                        print("Добавлена колонка last_updated в таблицу weekly_task")
    except Exception as e:
        print(f"Ошибка при создании таблиц для задач: {e}")
        db.create_all()
    
    # Миграция: добавление таблиц для рейд босса
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        if 'boss' not in tables or 'boss_task' not in tables or 'boss_task_solution' not in tables:
            db.create_all()
            print("Созданы таблицы для рейд босса")
        
        # Миграция: добавление новых таблиц для пользователей, дропов и выпавших дропов
        if 'boss_user' not in tables:
            db.create_all()
            print("Созданы таблицы для пользователей босса")
        
        if 'boss_drop' not in tables:
            db.create_all()
            print("Созданы таблицы для дропов босса")
        
        if 'boss_drop_reward' not in tables:
            db.create_all()
            print("Созданы таблицы для выпавших дропов")
        
        # Миграция: добавление колонки user_id в boss_task_solution, если её нет
        if 'boss_task_solution' in tables:
            columns = [col['name'] for col in inspector.get_columns('boss_task_solution')]
            if 'user_id' not in columns:
                with db.engine.begin() as conn:
                    # SQLite не поддерживает REFERENCES в ALTER TABLE, добавляем просто INTEGER
                    conn.execute(text('ALTER TABLE boss_task_solution ADD COLUMN user_id INTEGER'))
                    print("Добавлена колонка user_id в таблицу boss_task_solution")

        # Миграция: добавление колонки max_per_user в boss_drop, если её нет
        if 'boss_drop' in tables:
            columns = [col['name'] for col in inspector.get_columns('boss_drop')]
            if 'max_per_user' not in columns:
                with db.engine.begin() as conn:
                    conn.execute(text('ALTER TABLE boss_drop ADD COLUMN max_per_user INTEGER'))
                    print("Добавлена колонка max_per_user в таблицу boss_drop")

        # Миграция: добавление колонок task_id и class_id в boss_drop_reward, если их нет
        if 'boss_drop_reward' in tables:
            columns = [col['name'] for col in inspector.get_columns('boss_drop_reward')]
            if 'task_id' not in columns:
                with db.engine.begin() as conn:
                    # SQLite: без REFERENCES в ALTER TABLE
                    conn.execute(text('ALTER TABLE boss_drop_reward ADD COLUMN task_id INTEGER'))
                    print("Добавлена колонка task_id в таблицу boss_drop_reward")
            if 'class_id' not in columns:
                with db.engine.begin() as conn:
                    conn.execute(text('ALTER TABLE boss_drop_reward ADD COLUMN class_id INTEGER'))
                    print("Добавлена колонка class_id в таблицу boss_drop_reward")
        
        # Создание индексов для оптимизации (если их еще нет)
        try:
            # Проверяем и создаем индексы для boss_task
            if 'boss_task' in tables:
                existing_indexes = [idx['name'] for idx in inspector.get_indexes('boss_task')]
                if 'idx_boss_task_boss_id' not in existing_indexes:
                    with db.engine.begin() as conn:
                        conn.execute(text('CREATE INDEX IF NOT EXISTS idx_boss_task_boss_id ON boss_task(boss_id)'))
                        print("Создан индекс idx_boss_task_boss_id")

            # Проверяем и создаем индексы для boss_task_solution
            if 'boss_task_solution' in tables:
                existing_indexes = [idx['name'] for idx in inspector.get_indexes('boss_task_solution')]
                indexes_to_create = [
                    ('idx_boss_task_solution_boss_id', 'boss_id'),
                    ('idx_boss_task_solution_task_id', 'task_id'),
                    ('idx_boss_task_solution_user_id', 'user_id'),
                    ('idx_boss_task_solution_is_correct', 'is_correct'),
                ]
                for idx_name, col_name in indexes_to_create:
                    if idx_name not in existing_indexes:
                        with db.engine.begin() as conn:
                            conn.execute(text(f'CREATE INDEX IF NOT EXISTS {idx_name} ON boss_task_solution({col_name})'))
                            print(f"Создан индекс {idx_name}")

                # Уникальный индекс: только ОДНО правильное решение на задачу (защита от race condition)
                # SQLite: WHERE is_correct = 1; PostgreSQL: WHERE is_correct = TRUE
                with db.engine.begin() as conn:
                    conn.execute(text(
                        'CREATE UNIQUE INDEX IF NOT EXISTS uq_boss_task_solution_one_correct_per_task '
                        f'ON boss_task_solution(boss_id, task_id) WHERE is_correct = {_bool_true}'
                    ))
                    print("Проверен/создан уникальный индекс uq_boss_task_solution_one_correct_per_task")
            
            # Проверяем и создаем индексы для boss_drop
            if 'boss_drop' in tables:
                existing_indexes = [idx['name'] for idx in inspector.get_indexes('boss_drop')]
                if 'idx_boss_drop_boss_id' not in existing_indexes:
                    with db.engine.begin() as conn:
                        conn.execute(text('CREATE INDEX IF NOT EXISTS idx_boss_drop_boss_id ON boss_drop(boss_id)'))
                        print("Создан индекс idx_boss_drop_boss_id")
            
            # Проверяем и создаем индексы для boss_drop_reward
            if 'boss_drop_reward' in tables:
                existing_indexes = [idx['name'] for idx in inspector.get_indexes('boss_drop_reward')]
                indexes_to_create = [
                    ('idx_boss_drop_reward_boss_id', 'boss_id'),
                    ('idx_boss_drop_reward_user_id', 'user_id'),
                    ('idx_boss_drop_reward_drop_id', 'drop_id'),
                ]
                for idx_name, col_name in indexes_to_create:
                    if idx_name not in existing_indexes:
                        with db.engine.begin() as conn:
                            conn.execute(text(f'CREATE INDEX IF NOT EXISTS {idx_name} ON boss_drop_reward({col_name})'))
                            print(f"Создан индекс {idx_name}")

                # Уникальный индекс: один дроп за одну задачу для пользователя (если task_id указан)
                with db.engine.begin() as conn:
                    conn.execute(text(
                        'CREATE UNIQUE INDEX IF NOT EXISTS uq_boss_drop_reward_one_per_task '
                        'ON boss_drop_reward(boss_id, user_id, task_id) WHERE task_id IS NOT NULL'
                    ))
                    print("Проверен/создан уникальный индекс uq_boss_drop_reward_one_per_task")
        except Exception as e:
            print(f"Ошибка при создании индексов: {e}")
            # Индексы не критичны, продолжаем работу
    except Exception as e:
        print(f"Ошибка при создании таблиц для рейд босса: {e}")
        db.create_all()
    
    # Миграция: таблицы и настройки для битвы за территорию
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        if 'territory_region_config' not in tables or 'territory_region_state' not in tables:
            db.create_all()
            print("Созданы таблицы для битвы за территорию")
        
        # Таблица и колонка генератора заданий — до любого запроса к TerritoryRegionConfig
        if 'task_generator' not in tables:
            db.create_all()
            print("Создана таблица task_generator")
        if 'territory_region_config' in tables:
            columns = [col['name'] for col in inspector.get_columns('territory_region_config')]
            with db.engine.begin() as conn:
                if 'task_generator_id' not in columns:
                    conn.execute(text('ALTER TABLE territory_region_config ADD COLUMN task_generator_id INTEGER'))
                    print("Добавлена колонка task_generator_id в territory_region_config")
                if 'description' not in columns:
                    conn.execute(text('ALTER TABLE territory_region_config ADD COLUMN description TEXT'))
                    print("Добавлена колонка description в territory_region_config")
        
        if 'class' in tables:
            columns = [col['name'] for col in inspector.get_columns('class')]
            with db.engine.begin() as conn:
                if 'territory_fill_color' not in columns:
                    conn.execute(text('ALTER TABLE class ADD COLUMN territory_fill_color VARCHAR(20)'))
                    print("Добавлена колонка territory_fill_color в class")
                if 'territory_heraldry_filename' not in columns:
                    conn.execute(text('ALTER TABLE class ADD COLUMN territory_heraldry_filename VARCHAR(255)'))
                    print("Добавлена колонка territory_heraldry_filename в class")
        
        # Регионы Болгарии (28 областей): BG-01..BG-26, BG-28 Yambol, BG-27 Shumen
        BULGARIA_REGION_COUNT = 28
        default_bulgaria_names = [
            'Blagoevgrad', 'Burgas', 'Varna', 'Veliko Tarnovo', 'Vidin', 'Vratsa', 'Gabrovo', 'Dobrich',
            'Kardzhali', 'Kyustendil', 'Lovech', 'Montana', 'Pazardzhik', 'Pernik', 'Pleven', 'Plovdiv',
            'Razgrad', 'Ruse', 'Silistra', 'Sliven', 'Smolyan', 'Sofia-Grad', 'Sofia', 'Stara Zagora',
            'Targovishte', 'Haskovo', 'Yambol', 'Shumen'
        ]
        if 'territory_region_config' in tables and TerritoryRegionConfig.query.count() == 0:
            for i, name in enumerate(default_bulgaria_names):
                cfg = TerritoryRegionConfig(region_index=i, display_name=name, is_locked=(i == 21))  # Sofia-Grad
                db.session.add(cfg)
            db.session.commit()
            print("Заполнены настройки областей по умолчанию (Болгария)")
        elif 'territory_region_config' in tables:
            # Миграция: добавить недостающие регионы (если было 14, добавить 14..27)
            existing_indices = {r.region_index for r in TerritoryRegionConfig.query.all()}
            for i in range(BULGARIA_REGION_COUNT):
                if i not in existing_indices and i < len(default_bulgaria_names):
                    db.session.add(TerritoryRegionConfig(region_index=i, display_name=default_bulgaria_names[i], is_locked=(i == 21)))
            db.session.commit()
            if 'territory_region_state' in tables:
                existing_state_indices = {s.region_index for s in TerritoryRegionState.query.all()}
                for i in range(BULGARIA_REGION_COUNT):
                    if i not in existing_state_indices:
                        db.session.add(TerritoryRegionState(region_index=i, owner_class_id=None, owner_clan_id=None, strength=0))
                db.session.commit()
        
        if 'territory_region_state' in tables and TerritoryRegionState.query.count() == 0:
            for i in range(BULGARIA_REGION_COUNT):
                state = TerritoryRegionState(region_index=i, owner_class_id=None, owner_clan_id=None, strength=0)
                db.session.add(state)
            db.session.commit()
            print("Заполнены начальные состояния областей")
        
        if 'territory_battle_setting' not in tables:
            db.create_all()
            print("Создана таблица territory_battle_setting")
        tables = inspector.get_table_names()
        if 'territory_battle_setting' in tables:
            columns = [col['name'] for col in inspector.get_columns('territory_battle_setting')]
            with db.engine.begin() as conn:
                if 'capture_enabled' not in columns:
                    conn.execute(text(f'ALTER TABLE territory_battle_setting ADD COLUMN capture_enabled BOOLEAN DEFAULT {_bool_true} NOT NULL'))
                    print("Добавлена колонка capture_enabled в territory_battle_setting")
                if 'capture_start_time' not in columns:
                    conn.execute(text(f'ALTER TABLE territory_battle_setting ADD COLUMN capture_start_time {_datetime_type}'))
                    print("Добавлена колонка capture_start_time в territory_battle_setting")
                if 'capture_end_time' not in columns:
                    conn.execute(text(f'ALTER TABLE territory_battle_setting ADD COLUMN capture_end_time {_datetime_type}'))
                    print("Добавлена колонка capture_end_time в territory_battle_setting")
        if 'territory_battle_setting' in tables and TerritoryBattleSetting.query.count() == 0:
            s = TerritoryBattleSetting(registration_enabled=True)
            db.session.add(s)
            db.session.commit()
            print("Создана запись настроек битвы за территорию")
        if 'clan_territory_marker' not in tables:
            db.create_all()
            print("Создана таблица clan_territory_marker")
        tables = inspector.get_table_names()
        if 'territory_region_structure' not in tables:
            db.create_all()
            print("Создана таблица territory_region_structure")
    except Exception as e:
        print(f"Ошибка при миграции битвы за территорию: {e}")
        db.create_all()

    # Таблица записей об обновлениях игры
    try:
        from sqlalchemy import inspect as _insp, text
        inspector = _insp(db.engine)
        tables = inspector.get_table_names()
        if 'game_update' not in tables:
            db.create_all()
            print("Создана таблица game_update")
        elif 'game_update' in tables:
            columns = [col['name'] for col in inspector.get_columns('game_update')]
            if 'show_on_main' not in columns:
                with db.engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE game_update ADD COLUMN show_on_main BOOLEAN DEFAULT {_bool_false} NOT NULL'))
                print("Добавлена колонка show_on_main в game_update")
    except Exception as e:
        print(f"Ошибка при создании таблицы game_update: {e}")
        db.create_all()

    # Лавка предметов (shop_item, shop_item_effect, user_shop_purchase)
    try:
        from sqlalchemy import inspect as _inspect
        inspector = _inspect(db.engine)
        tables = inspector.get_table_names()
        if 'shop_item' not in tables or 'shop_item_effect' not in tables or 'user_shop_purchase' not in tables:
            db.create_all()
            print("Созданы таблицы лавки: shop_item, shop_item_effect, user_shop_purchase")
        if 'shop_item' in tables:
            columns = [col['name'] for col in inspector.get_columns('shop_item')]
            with db.engine.begin() as conn:
                if 'image_filename' not in columns:
                    conn.execute(text('ALTER TABLE shop_item ADD COLUMN image_filename VARCHAR(255)'))
                    print("Добавлена колонка image_filename в shop_item")
                if 'description' not in columns:
                    conn.execute(text('ALTER TABLE shop_item ADD COLUMN description TEXT'))
                    print("Добавлена колонка description в shop_item")
                if 'category' not in columns:
                    conn.execute(text("ALTER TABLE shop_item ADD COLUMN category VARCHAR(20) DEFAULT 'enhancement'"))
                    print("Добавлена колонка category в shop_item")
                if 'sort_order' not in columns:
                    conn.execute(text('ALTER TABLE shop_item ADD COLUMN sort_order INTEGER DEFAULT 0'))
                    print("Добавлена колонка sort_order в shop_item")
                if 'shop_context' not in columns:
                    conn.execute(text("ALTER TABLE shop_item ADD COLUMN shop_context VARCHAR(20) NOT NULL DEFAULT 'territory'"))
                    print("Добавлена колонка shop_context в shop_item")
                if 'equipment_slot' not in columns:
                    conn.execute(text("ALTER TABLE shop_item ADD COLUMN equipment_slot VARCHAR(20)"))
                    print("Добавлена колонка equipment_slot в shop_item")
                if 'grade' not in columns:
                    conn.execute(text("ALTER TABLE shop_item ADD COLUMN grade VARCHAR(5)"))
                    print("Добавлена колонка grade в shop_item")
                if 'special_type' not in columns:
                    conn.execute(text("ALTER TABLE shop_item ADD COLUMN special_type VARCHAR(50)"))
                    print("Добавлена колонка special_type в shop_item")
                if 'chest_type' not in columns:
                    conn.execute(text('ALTER TABLE shop_item ADD COLUMN chest_type VARCHAR(20)'))
                    print("Добавлена колонка chest_type в shop_item")
                if 'chest_image_open_filename' not in columns:
                    conn.execute(text('ALTER TABLE shop_item ADD COLUMN chest_image_open_filename VARCHAR(255)'))
                    print("Добавлена колонка chest_image_open_filename в shop_item")
        tables = inspector.get_table_names()
        if 'shop_chest_drop_option' not in tables or 'user_chest_drop_grant' not in tables:
            db.create_all()
            print("Созданы таблицы shop_chest_drop_option и/или user_chest_drop_grant")
        tables = inspector.get_table_names()
        if 'shop_chest_drop_option' in tables:
            sco_col_names = {c['name'] for c in inspector.get_columns('shop_chest_drop_option')}
            with db.engine.begin() as conn:
                if 'description' not in sco_col_names:
                    conn.execute(text('ALTER TABLE shop_chest_drop_option ADD COLUMN description TEXT'))
                    print("Добавлена колонка description в shop_chest_drop_option")
            if is_pg:
                with db.engine.begin() as conn:
                    for stmt in (
                        'ALTER TABLE shop_chest_drop_option ALTER COLUMN title DROP NOT NULL',
                        'ALTER TABLE shop_chest_drop_option ALTER COLUMN grant_shop_item_id DROP NOT NULL',
                    ):
                        try:
                            conn.execute(text(stmt))
                        except Exception as _e:
                            print(f"Пропуск миграции shop_chest_drop_option ({stmt}): {_e}")
            else:
                # SQLite: PRAGMA показывает NOT NULL; пересоздаём таблицу один раз при жёстких ограничениях
                try:
                    with db.engine.connect() as c2:
                        pragma_rows = c2.execute(text('PRAGMA table_info(shop_chest_drop_option)')).fetchall()
                    need_rebuild = any(
                        (r[1] in ('title', 'grant_shop_item_id') and int(r[3] or 0) == 1)
                        for r in pragma_rows
                    )
                    if need_rebuild:
                        with db.engine.begin() as conn:
                            conn.execute(text('DROP TABLE IF EXISTS shop_chest_drop_option__new'))
                            conn.execute(text(
                                'CREATE TABLE shop_chest_drop_option__new ('
                                'id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, '
                                'shop_item_id INTEGER NOT NULL, '
                                'title VARCHAR(200), '
                                'description TEXT, '
                                'chance_tier VARCHAR(20) NOT NULL, '
                                'max_per_user INTEGER NOT NULL, '
                                'grant_shop_item_id INTEGER, '
                                'sort_order INTEGER NOT NULL, '
                                'FOREIGN KEY(shop_item_id) REFERENCES shop_item (id), '
                                'FOREIGN KEY(grant_shop_item_id) REFERENCES shop_item (id))'
                            ))
                            has_desc = any(r[1] == 'description' for r in pragma_rows)
                            if has_desc:
                                conn.execute(text(
                                    'INSERT INTO shop_chest_drop_option__new '
                                    '(id, shop_item_id, title, description, chance_tier, max_per_user, grant_shop_item_id, sort_order) '
                                    'SELECT id, shop_item_id, title, description, chance_tier, max_per_user, grant_shop_item_id, sort_order '
                                    'FROM shop_chest_drop_option'
                                ))
                            else:
                                conn.execute(text(
                                    'INSERT INTO shop_chest_drop_option__new '
                                    '(id, shop_item_id, title, description, chance_tier, max_per_user, grant_shop_item_id, sort_order) '
                                    'SELECT id, shop_item_id, title, NULL, chance_tier, max_per_user, grant_shop_item_id, sort_order '
                                    'FROM shop_chest_drop_option'
                                ))
                            conn.execute(text('DROP TABLE shop_chest_drop_option'))
                            conn.execute(text('ALTER TABLE shop_chest_drop_option__new RENAME TO shop_chest_drop_option'))
                        print("Таблица shop_chest_drop_option пересоздана (SQLite: NULL для title и grant_shop_item_id)")
                except Exception as _e:
                    print(f"Миграция shop_chest_drop_option (SQLite): {_e}")
        tables = inspector.get_table_names()
        if 'user_shop_purchase' in tables:
            usp_cols = [c['name'] for c in inspector.get_columns('user_shop_purchase')]
            with db.engine.begin() as conn:
                if 'chest_opened_at' not in usp_cols:
                    conn.execute(text(f'ALTER TABLE user_shop_purchase ADD COLUMN chest_opened_at {_datetime_type}'))
                    print("Добавлена колонка chest_opened_at в user_shop_purchase")
                if 'chest_drop_option_id' not in usp_cols:
                    conn.execute(text('ALTER TABLE user_shop_purchase ADD COLUMN chest_drop_option_id INTEGER'))
                    print("Добавлена колонка chest_drop_option_id в user_shop_purchase")
                if 'weapon_enchant_level' not in usp_cols:
                    conn.execute(text('ALTER TABLE user_shop_purchase ADD COLUMN weapon_enchant_level INTEGER DEFAULT 0'))
                    print("Добавлена колонка weapon_enchant_level в user_shop_purchase")
        # Создаём таблицы для Демогorgonов и лока планировщика, если их ещё нет
        if 'demogorgon_army' not in tables or 'demogorgon_damage' not in tables or 'scheduler_instance_lock' not in tables:
            db.create_all()
            print("Созданы таблицы demogorgon_army/demogorgon_damage/scheduler_instance_lock (если их не было)")
        if 'scheduler_instance_lock' in tables:
            lock_columns = [col['name'] for col in inspector.get_columns('scheduler_instance_lock')]
            if 'owner_pid' not in lock_columns:
                with db.engine.begin() as conn:
                    conn.execute(text("ALTER TABLE scheduler_instance_lock ADD COLUMN owner_pid INTEGER"))
                    print("Добавлена колонка owner_pid в scheduler_instance_lock")
        if 'demogorgon_army' in tables:
            army_columns = [col['name'] for col in inspector.get_columns('demogorgon_army')]
            if 'shop_item_id' not in army_columns:
                with db.engine.begin() as conn:
                    conn.execute(text("ALTER TABLE demogorgon_army ADD COLUMN shop_item_id INTEGER"))
                    print("Добавлена колонка shop_item_id в demogorgon_army")
    except Exception as e:
        print(f"Ошибка при создании таблиц лавки: {e}")
        db.create_all()

    # Отдельно от большого try лавки: иначе при частичной ошибке выше колонка заточки могла не создаться,
    # а db.create_all() не добавляет поля в уже существующие таблицы.
    try:
        from sqlalchemy import inspect as _insp_usp, text as _text_usp
        _inspector_usp = _insp_usp(db.engine)
        _tables_usp = _inspector_usp.get_table_names()
        if 'user_shop_purchase' in _tables_usp:
            _usp_col_names = {c['name'] for c in _inspector_usp.get_columns('user_shop_purchase')}
            if 'weapon_enchant_level' not in _usp_col_names:
                with db.engine.begin() as _conn_usp:
                    _conn_usp.execute(_text_usp('ALTER TABLE user_shop_purchase ADD COLUMN weapon_enchant_level INTEGER DEFAULT 0'))
                print('Добавлена колонка weapon_enchant_level в user_shop_purchase (отдельная миграция)')
    except Exception as _e_usp:
        print(f'Миграция weapon_enchant_level (отдельный блок): {_e_usp}')

    # Миграция: кланы и пользователи (character_name, clan_id, avatar, territory stats)
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        if 'clan' not in tables or 'clan_join_request' not in tables or 'user_territory_stats' not in tables or 'clan_chat_message' not in tables:
            db.create_all()
            print("Созданы таблицы clan, clan_join_request, user_territory_stats, clan_chat_message")
        if 'clan_recruitment_ad' not in tables:
            db.create_all()
            print("Создана таблица clan_recruitment_ad")
        if 'clan_search_chat_message' not in tables:
            db.create_all()
            print("Создана таблица clan_search_chat_message")
        # Миграция: колонка guest_key и user_id NULLABLE в чате с администратором (битва за территорию)
        if 'territory_admin_chat_message' in tables:
            tac_cols = inspector.get_columns('territory_admin_chat_message')
            tac_column_names = [c['name'] for c in tac_cols]
            user_id_nullable = next((c.get('nullable', True) for c in tac_cols if c['name'] == 'user_id'), True)
            with db.engine.begin() as conn:
                if 'guest_key' not in tac_column_names:
                    conn.execute(text('ALTER TABLE territory_admin_chat_message ADD COLUMN guest_key VARCHAR(64)'))
                    print("Добавлена колонка guest_key в таблицу territory_admin_chat_message")
                # Разрешить NULL в user_id для сообщений гостей (PostgreSQL)
                if is_pg and not user_id_nullable:
                    conn.execute(text('ALTER TABLE territory_admin_chat_message ALTER COLUMN user_id DROP NOT NULL'))
                    print("Колонка user_id в territory_admin_chat_message: разрешён NULL")
        if 'user' in tables:
            columns = [col['name'] for col in inspector.get_columns('user')]
            with db.engine.begin() as conn:
                if 'character_name' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN character_name VARCHAR(200)'))
                    print("Добавлена колонка character_name в user")
                if 'avatar_filename' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN avatar_filename VARCHAR(255)'))
                    print("Добавлена колонка avatar_filename в user")
                if 'clan_id' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN clan_id INTEGER'))
                    print("Добавлена колонка clan_id в user")
                if 'level' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN level INTEGER DEFAULT 1'))
                    print("Добавлена колонка level в user")
                if 'experience' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN experience INTEGER DEFAULT 0'))
                    print("Добавлена колонка experience в user")
                if 'damage_skill' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN damage_skill INTEGER DEFAULT 0'))
                    print("Добавлена колонка damage_skill в user")
                if 'defense_skill' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN defense_skill INTEGER DEFAULT 0'))
                    print("Добавлена колонка defense_skill в user")
                if 'energy_skill' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN energy_skill INTEGER DEFAULT 0'))
                    print("Добавлена колонка energy_skill в user")
                if 'current_energy' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN current_energy INTEGER'))
                    print("Добавлена колонка current_energy в user")
                if 'energy_last_refill_at' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN energy_last_refill_at TIMESTAMP'))
                    print("Добавлена колонка energy_last_refill_at в user")
                if 'nums_balance' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN nums_balance INTEGER DEFAULT 0 NOT NULL'))
                    print("Добавлена колонка nums_balance в user")
                if 'clan_rank' not in columns:
                    conn.execute(text('ALTER TABLE user ADD COLUMN clan_rank VARCHAR(20)'))
                    print("Добавлена колонка clan_rank в user")
                if 'clan_join_ban_until' not in columns:
                    conn.execute(text('ALTER TABLE "user" ADD COLUMN clan_join_ban_until TIMESTAMP'))
                    print("Добавлена колонка clan_join_ban_until в user")
                if 'ability_class' not in columns:
                    conn.execute(text('ALTER TABLE "user" ADD COLUMN ability_class VARCHAR(20)'))
                    print("Добавлена колонка ability_class в user")
        if 'clan' in tables:
            clan_columns = [col['name'] for col in inspector.get_columns('clan')]
            if 'can_use_gif_flag' not in clan_columns:
                with db.engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE clan ADD COLUMN can_use_gif_flag BOOLEAN DEFAULT {_bool_false} NOT NULL'))
                    print("Добавлена колонка can_use_gif_flag в clan")
            if 'max_members' not in clan_columns:
                with db.engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE clan ADD COLUMN max_members INTEGER DEFAULT {CLAN_DEFAULT_MAX_MEMBERS} NOT NULL'))
                    print("Добавлена колонка max_members в clan")
            if 'accept_ban_until' not in clan_columns:
                with db.engine.begin() as conn:
                    conn.execute(text('ALTER TABLE clan ADD COLUMN accept_ban_until TIMESTAMP'))
                    print("Добавлена колонка accept_ban_until в clan")
        if 'clan_join_request' in tables:
            req_columns = [col['name'] for col in inspector.get_columns('clan_join_request')]
            if 'message' not in req_columns:
                with db.engine.begin() as conn:
                    conn.execute(text('ALTER TABLE clan_join_request ADD COLUMN message VARCHAR(100)'))
                    print("Добавлена колонка message в clan_join_request")
        if 'territory_task' not in tables:
            db.create_all()
            print("Создана таблица territory_task")
        if 'territory_task' in tables and TerritoryTask.query.count() == 0:
            default_tasks = [
                ('Сумма', 'Чему равна сумма 15 + 27?', '42', 10),
                ('Произведение', 'Чему равно 6 × 8?', '48', 10),
                ('Квадрат', 'Чему равен квадрат числа 7?', '49', 10),
                ('Уравнение', 'Найдите x: 2x + 10 = 24', '7', 15),
                ('Периметр', 'Периметр квадрата 20 см. Чему равна сторона?', '5', 10),
                ('Дробь', 'Сократите дробь 12/18 до несократимой. Напишите только числитель.', '2', 15),
                ('Степень', 'Чему равно 2^5?', '32', 10),
                ('Проценты', '20% от 150 — это сколько?', '30', 10),
                ('Площадь', 'Площадь прямоугольника 24 см², одна сторона 4 см. Чему равна вторая?', '6', 15),
                ('Среднее', 'Среднее арифметическое чисел 10, 20 и 30?', '20', 10),
            ]
            for title, text, answer, xp in default_tasks:
                db.session.add(TerritoryTask(title=title, text=text, correct_answer=answer, xp_reward=xp))
            db.session.commit()
            print("Заполнены задачи для битвы за территорию")
        if 'territory_region_state' in tables:
            columns = [col['name'] for col in inspector.get_columns('territory_region_state')]
            if 'owner_clan_id' not in columns:
                with db.engine.begin() as conn:
                    conn.execute(text('ALTER TABLE territory_region_state ADD COLUMN owner_clan_id INTEGER'))
                    print("Добавлена колонка owner_clan_id в territory_region_state")
    except Exception as e:
        print(f"Ошибка при миграции кланов: {e}")
        db.create_all()

    # Повторно: создать таблицы новых моделей, добавленных после миграций выше
    ensure_database_tables()

    # Создание директорий для загрузки изображений
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.root_path, 'static', 'uploads', 'territory_heraldry'), exist_ok=True)
    os.makedirs(os.path.join(app.root_path, app.config['AVATAR_FOLDER']), exist_ok=True)
    os.makedirs(os.path.join(app.root_path, app.config['CLAN_FLAG_FOLDER']), exist_ok=True)
    
    # Создание администратора по умолчанию (если его нет)
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(username='admin', is_admin=True)
        admin.set_password('admin')  # Пароль по умолчанию - измените его!
        db.session.add(admin)
        db.session.commit()
    
    # Проверяем, есть ли активная задача, если нет - создаем из нерешенных
    active_task = WeeklyTask.query.filter_by(is_active=True).first()
    if not active_task:
        all_tasks = WeeklyTask.query.all()
        if all_tasks:
            unsolved_tasks = [task for task in all_tasks if not task.is_solved()]
            if unsolved_tasks:
                # Выбираем случайную задачу из нерешенных
                new_task = random.choice(unsolved_tasks)
                new_task.is_active = True
                new_task.last_updated = datetime.now()
                db.session.commit()
                print(f"Активирована задача недели: {new_task.title}")
            elif all_tasks:
                # Если все задачи решены, активируем первую
                first_task = all_tasks[0]
                first_task.is_active = True
                first_task.last_updated = datetime.now()
                db.session.commit()
                print(f"Активирована задача недели (все задачи решены): {first_task.title}")
    
    # Запуск планировщика задач: только один живой экземпляр (через распределённый лок).
    # VALERA_SKIP_SCHEDULER=1 — вспомогательные процессы (боты) не забирают этот лок.
    if os.environ.get('VALERA_SKIP_SCHEDULER') != '1' and not scheduler.running and _scheduler_try_acquire_lock():
        # scheduler.start() нельзя вызывать, пока исполняется тело app.py.
        # Поток планировщика распаковывает задачи и снова импортирует этот модуль,
        # а add_job ждёт этот же поток: получается взаимная блокировка.

        # Проверяем, не пропущена ли дата обновления задачи
        active_task = WeeklyTask.query.filter_by(is_active=True).first()
        if active_task and active_task.last_updated:
            # Вычисляем следующее воскресенье от времени последнего обновления
            task_update_time = active_task.last_updated
            if task_update_time.tzinfo:
                task_update_time = task_update_time.replace(tzinfo=None)
            
            # Вычисляем следующее воскресенье в 09:00 от времени обновления задачи
            days_until_sunday = (6 - task_update_time.weekday()) % 7
            if days_until_sunday == 0:
                target_time = task_update_time.replace(hour=9, minute=0, second=0, microsecond=0)
                if task_update_time >= target_time:
                    days_until_sunday = 7
            
            next_sunday_from_update = task_update_time.replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=days_until_sunday)
            
            # Если следующее воскресенье уже прошло, обновляем задачу сейчас
            now = datetime.now()
            if next_sunday_from_update < now:
                print(f"Обнаружена пропущенная дата обновления задачи ({next_sunday_from_update}). Обновляю задачу сейчас...")
                update_weekly_task()
                print("Задача обновлена. Планирую следующее обновление на воскресенье в 09:00")
        
        # Добавляем регулярную задачу на каждое воскресенье в 09:00
        scheduler.add_job(
            update_weekly_task,
            'cron',
            day_of_week='sun',
            hour=9,
            minute=0,
            id='update_weekly_task',
            replace_existing=True
        )
        # Тик армии Демогorgonов: раз в DEMOGORGON_DAMAGE_TICK_SECONDS
        scheduler.add_job(
            _demogorgon_tick,
            'interval',
            seconds=DEMOGORGON_DAMAGE_TICK_SECONDS,
            id='demogorgon_tick',
            replace_existing=True
        )
        scheduler.add_job(
            _territory_world_events_tick,
            'interval',
            minutes=5,
            id='territory_world_events_tick',
            replace_existing=True
        )
        # Продление лока планировщика
        scheduler.add_job(
            _scheduler_renew_lock,
            'interval',
            seconds=SCHEDULER_LOCK_RENEW_SECONDS,
            id='scheduler_lock_renew',
            replace_existing=True
        )
        def _start_scheduler_after_import():
            import importlib
            # Дождаться конца текущего импорта, иначе unpickle задачи снова возьмёт import lock.
            importlib.import_module(__name__)
            try:
                if not scheduler.running:
                    scheduler.start()
                    print("Планировщик задач запущен в этом экземпляре. Задача недели будет обновляться каждое воскресенье в 09:00")
            except Exception as exc:
                logger.error(f'Не удалось запустить планировщик: {exc}')
            try:
                _start_territory_bots(require_reloader=False)
            except Exception as exc:
                logger.error(f'Не удалось запустить ботов территории: {exc}')

        import threading
        threading.Thread(
            target=_start_scheduler_after_import,
            daemon=True,
            name='scheduler-boot',
        ).start()

# Маршруты авторизации
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password')
        
        user = User.query.filter(func.lower(User.username) == username.lower()).first() if username else None
        
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            if user.is_admin:
                return redirect(url_for('index'))
            return redirect(url_for('cabinet'))
        else:
            flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('login.html', registration_enabled=get_territory_registration_enabled())

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы успешно вышли из системы', 'info')
    return redirect(url_for('index'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if not get_territory_registration_enabled():
        flash('Регистрация временно отключена администратором.', 'info')
        return redirect(url_for('index'))
    if current_user.is_authenticated:
        return redirect(url_for('cabinet'))
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password')
        password_confirm = request.form.get('password_confirm')
        character_name = (request.form.get('character_name') or '').strip()
        if not username or len(username) < 3:
            flash('Логин должен быть не менее 3 символов', 'error')
            return render_template('register.html')
        if ' ' in username:
            flash('Логин не может содержать пробелы', 'error')
            return render_template('register.html')
        if not re.match(r'^[a-zA-Z0-9_]+$', username):
            flash('Логин может содержать только латинские буквы, цифры и символ _', 'error')
            return render_template('register.html')
        if User.query.filter(func.lower(User.username) == username.lower()).first():
            flash('Такой логин уже занят', 'error')
            return render_template('register.html')
        if not password or len(password) < 6:
            flash('Пароль должен быть не менее 6 символов', 'error')
            return render_template('register.html')
        if ' ' in password:
            flash('Пароль не может содержать пробелы', 'error')
            return render_template('register.html')
        if password != password_confirm:
            flash('Пароли не совпадают', 'error')
            return render_template('register.html')
        is_valid, err = validate_user_name(character_name if character_name else 'A')
        if character_name and not is_valid:
            flash(err or 'Некорректное имя персонажа', 'error')
            return render_template('register.html')
        user = User(username=username, character_name=character_name or username)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        grant_default_territory_shop_items(user)
        db.session.commit()
        login_user(user)
        flash('Регистрация успешна! Добро пожаловать.', 'info')
        return redirect(url_for('territory_battle_rules'))
    return render_template('register.html')


@app.route('/cabinet')
@login_required
def cabinet():
    # Администратор не имеет доступа к личному кабинету
    if current_user.is_admin:
        flash('Администратор не имеет доступа к личному кабинету.', 'info')
        return redirect(url_for('index'))
    """Личный кабинет пользователя"""
    user = current_user
    user.ensure_energy_refill()
    db.session.commit()
    clan = user.clan_obj
    pending_request = ClanJoinRequest.query.filter_by(
        user_id=user.id, status='pending'
    ).first()
    clan_data = None
    if clan:
        territories = TerritoryRegionState.query.filter_by(owner_clan_id=clan.id).order_by(
            TerritoryRegionState.region_index
        ).all()
        regions_cfg = {r.region_index: r.display_name for r in TerritoryRegionConfig.query.all()}
        from functools import partial

        def _clan_can_accept_requests(u, c):
            if not c or u.clan_id != c.id:
                return False
            if c.owner_id == u.id:
                return True
            return (u.clan_rank or CLAN_RANK_VASSAL) in (CLAN_RANK_DUKE, CLAN_RANK_MARQUIS)

        def _clan_can_kick_members(u, c):
            if not c or u.clan_id != c.id:
                return False
            if c.owner_id == u.id:
                return True
            return (u.clan_rank or CLAN_RANK_VASSAL) == CLAN_RANK_DUKE

        can_accept = _clan_can_accept_requests(user, clan)
        can_kick = _clan_can_kick_members(user, clan)

        clan_data = {
            'clan': clan.to_dict(),
            'members': [{
                'id': u.id,
                'username': u.username,
                'character_name': u.character_name or u.username,
                'avatar_url': url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if u.avatar_filename else None,
                'level': u.level or 1,
                'is_owner': u.id == clan.owner_id,
                'rank': u.clan_rank,
                'title': u.clan_title
            } for u in clan.members_rel],
            'territories': [{
                'region_index': t.region_index,
                'display_name': regions_cfg.get(t.region_index, f'Зона {t.region_index+1}'),
                'strength': t.strength
            } for t in territories],
            'pending_requests': [{
                'id': r.id,
                'user_id': r.user_id,
                'username': r.user.username,
                'character_name': r.user.character_name or r.user.username,
                'message': r.message
            } for r in clan.join_requests if r.status == 'pending'] if can_accept else [],
            'can_manage_requests': can_accept,
            'can_kick_members': can_kick,
        }
    from achievements import get_achievements_payload, get_extended_stats
    from abilities import ability_points_available
    _check_achievements(user.id)
    db.session.commit()
    return render_template(
        'cabinet.html',
        user=user,
        ability_points_available=ability_points_available(user),
        clan_data=clan_data,
        pending_request=pending_request,
        avatar_url=url_for('static', filename=_avatar_static_filename(user.avatar_filename)) if user.avatar_filename else None,
        clan_gif_flag_price=CLAN_GIF_FLAG_PRICE,
        clan_rename_price=CLAN_RENAME_PRICE,
        clan_extra_slot_price=CLAN_EXTRA_SLOT_PRICE,
        clan_max_members_limit=CLAN_MAX_MEMBERS_LIMIT,
        character_rename_price=CHARACTER_RENAME_PRICE,
        extended_stats=get_extended_stats(user.id),
        achievements_payload=get_achievements_payload(user.id),
    )


@app.route('/api/cabinet/achievements')
@login_required
def api_cabinet_achievements():
    """Достижения и расширенная статистика."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Недоступно'}), 403
    from achievements import get_achievements_payload, get_extended_stats
    sync_newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'stats': get_extended_stats(current_user.id),
        'achievements': get_achievements_payload(current_user.id),
        'newly_unlocked': sync_newly,
        'nums_balance': current_user.nums_balance or 0,
    })


@app.route('/api/cabinet/profile', methods=['POST'])
@login_required
def api_cabinet_profile():
    """Обновить профиль: avatar (имя персонажа меняется только платно через /api/cabinet/rename-character)."""
    user = current_user
    data = request.form
    avatar_changed = False
    if 'avatar' in request.files:
        f = request.files['avatar']
        if f and f.filename and f.filename.rsplit('.', 1)[-1].lower() in ALLOWED_EXTENSIONS:
            folder = os.path.join(app.root_path, app.config['AVATAR_FOLDER'])
            os.makedirs(folder, exist_ok=True)
            filename = f'user_{user.id}_{secure_filename(f.filename)}'
            f.save(os.path.join(folder, filename))
            # Путь относительно static (без "static/"), иначе url_for даёт /static/static/...
            user.avatar_filename = f'uploads/avatars/{filename}'
            avatar_changed = True
    newly = []
    if avatar_changed:
        from achievements import increment_counter, COUNTER_AVATAR_SET
        increment_counter(user.id, COUNTER_AVATAR_SET)
        newly = _check_achievements(user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'avatar_url': url_for('static', filename=_avatar_static_filename(user.avatar_filename)) if user.avatar_filename else None,
        'newly_unlocked': newly,
    })


@app.route('/api/cabinet/rename-character', methods=['POST'])
@login_required
def api_cabinet_rename_character():
    """Платное изменение имени персонажа (списание с баланса Нумов)."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or {}
    new_name = (data.get('character_name') or '').strip()
    if not new_name:
        return jsonify({'success': False, 'error': 'Введите новое имя'}), 400
    is_valid, err = validate_user_name(new_name)
    if not is_valid:
        return jsonify({'success': False, 'error': err}), 400
    if len(new_name) > MAX_USER_NAME_LENGTH:
        return jsonify({'success': False, 'error': f'Имя не может быть длиннее {MAX_USER_NAME_LENGTH} символов'}), 400
    balance = current_user.nums_balance or 0
    if balance < CHARACTER_RENAME_PRICE:
        return jsonify({
            'success': False,
            'error': 'Недостаточно Нумов',
            'balance': balance,
            'price': CHARACTER_RENAME_PRICE,
        }), 400
    current_user.nums_balance = balance - CHARACTER_RENAME_PRICE
    current_user.character_name = new_name
    from achievements import increment_counter, COUNTER_RENAMES
    increment_counter(current_user.id, COUNTER_RENAMES)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'character_name': current_user.character_name,
        'balance': current_user.nums_balance,
        'newly_unlocked': newly,
    })


@app.route('/api/cabinet/skills', methods=['POST'])
@login_required
def api_cabinet_skills():
    """Сохранить распределение очков навыков (damage_skill, defense_skill, energy_skill)."""
    user = current_user
    if user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or request.form
    try:
        d = int(data.get('damage_skill', 0))
        df = int(data.get('defense_skill', 0))
        e = int(data.get('energy_skill', 0))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректные значения'}), 400
    if d < 0 or df < 0 or e < 0:
        return jsonify({'success': False, 'error': 'Значения не могут быть отрицательными'}), 400
    if d < (user.damage_skill or 0) or df < (user.defense_skill or 0) or e < (user.energy_skill or 0):
        return jsonify({'success': False, 'error': 'Нельзя уменьшить уже сохранённые характеристики. Можно только тратить новые очки.'}), 400
    total_allowed = skill_points_total_for_level(user.level or 1)
    if d + df + e > total_allowed:
        return jsonify({'success': False, 'error': f'Нельзя потратить больше {total_allowed} очков'}), 400
    user.damage_skill = d
    user.defense_skill = df
    user.energy_skill = e
    newly = _check_achievements(user.id)
    db.session.commit()
    user.ensure_energy_refill()
    return jsonify({
        'success': True,
        'damage': user.damage,
        'defense': user.defense,
        'energy': user.energy,
        'current_energy': user.current_energy_value,
        'skill_points_available': user.skill_points_available,
        'newly_unlocked': newly,
    })


@app.route('/api/cabinet/abilities')
@login_required
def api_cabinet_abilities():
    """Дерево умений: каталог, прогресс и бонусы."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Недоступно'}), 403
    from abilities import get_abilities_payload
    return jsonify({'success': True, **get_abilities_payload(current_user)})


@app.route('/api/cabinet/abilities/choose-class', methods=['POST'])
@login_required
def api_cabinet_abilities_choose_class():
    """Однократный выбор класса умений (ветки дерева)."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Недоступно'}), 403
    data = request.get_json() or {}
    branch_id = (data.get('branch_id') or data.get('class_id') or '').strip()
    if not branch_id:
        return jsonify({'success': False, 'error': 'branch_id обязателен'}), 400
    from abilities import choose_ability_class, get_abilities_payload
    ok, err = choose_ability_class(current_user, branch_id)
    if not ok:
        return jsonify({'success': False, 'error': err}), 400
    db.session.commit()
    return jsonify({'success': True, **get_abilities_payload(current_user)})


@app.route('/api/cabinet/abilities/upgrade', methods=['POST'])
@login_required
def api_cabinet_abilities_upgrade():
    """Прокачать умение на 1 ранг."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Недоступно'}), 403
    data = request.get_json() or {}
    code = (data.get('ability_code') or '').strip()
    if not code:
        return jsonify({'success': False, 'error': 'ability_code обязателен'}), 400
    from abilities import upgrade_ability, get_abilities_payload
    ok, err = upgrade_ability(current_user, code)
    if not ok:
        return jsonify({'success': False, 'error': err}), 400
    db.session.commit()
    current_user.ensure_energy_refill()
    db.session.commit()
    payload = get_abilities_payload(current_user)
    return jsonify({
        'success': True,
        'damage': current_user.damage,
        'defense': current_user.defense,
        'energy': current_user.energy,
        'current_energy': current_user.current_energy_value,
        **payload,
    })


def _shop_item_to_dict(item, include_effects=False):
    """Словарь товара для API (image_url, без эффектов по умолчанию)."""
    d = {
        'id': item.id,
        'name': item.name,
        'description': item.description or '',
        'price': item.price,
        'category': item.category,
        'image_url': url_for('static', filename=_avatar_static_filename(item.image_filename)) if item.image_filename else None,
        'equipment_slot': item.equipment_slot,
        'grade': (item.grade or '').strip().lower() or None,
        'special_type': (item.special_type or '').strip().lower() or None,
        'chest_type': (item.chest_type or '').strip().lower() or None,
        'chest_image_open_url': (
            url_for('static', filename=_avatar_static_filename(item.chest_image_open_filename))
            if getattr(item, 'chest_image_open_filename', None)
            else None
        ),
    }
    if include_effects:
        d['effects'] = [
            {'effect_type': e.effect_type, 'percent_change': e.percent_change, 'target': e.target, 'duration_minutes': e.duration_minutes}
            for e in item.effects
        ]
    if item.category == SHOP_CATEGORY_CHEST and include_effects:
        d['chest_drop_options'] = [
            {
                'id': o.id,
                'title': o.title,
                'description': (getattr(o, 'description', None) or '').strip() or None,
                'chance_tier': (o.chance_tier or CHEST_DROP_CHANCE_TIER_HIGH).strip().lower(),
                'max_per_user': int(o.max_per_user or 1),
                'grant_shop_item_id': o.grant_shop_item_id,
                'sort_order': o.sort_order,
            }
            for o in (item.chest_drop_options or [])
        ]
    return d


def _chest_drop_player_label(opt: ShopChestDropOption | None) -> str:
    """Текст дропа для игрока: при неигровой награде — description; иначе заголовок."""
    if not opt:
        return 'Награда'
    desc = (getattr(opt, 'description', None) or '').strip()
    if desc:
        return desc
    return (opt.title or '').strip() or 'Награда'


def _chest_animation_theme(chest_type: str | None) -> str:
    """Тема 3D-сундука: очень редкий → алмазный (very_low), редкий → средний, обычный → высокий."""
    t = (chest_type or '').strip().lower()
    if t == CHEST_TYPE_VERY_RARE:
        return CHEST_DROP_CHANCE_TIER_VERY_LOW
    if t == CHEST_TYPE_RARE:
        return CHEST_DROP_CHANCE_TIER_MEDIUM
    return CHEST_DROP_CHANCE_TIER_HIGH


def _chest_drop_icons_by_tier(item: ShopItem) -> dict:
    """Для сундука: иконки возможных товаров-наград по уровню шанса (лавка/инвентарь)."""
    empty = {'high': [], 'medium': [], 'very_low': []}
    if not item or item.category != SHOP_CATEGORY_CHEST:
        return empty
    seen: dict[str, set[int]] = {k: set() for k in empty}
    out = {k: [] for k in empty}
    for o in item.chest_drop_options or []:
        if not o.grant_shop_item_id:
            continue
        gi = o.grant_shop_item
        if not gi:
            continue
        tier = (o.chance_tier or CHEST_DROP_CHANCE_TIER_HIGH).strip().lower()
        if tier not in out:
            tier = CHEST_DROP_CHANCE_TIER_HIGH
        gid = int(gi.id)
        if gid in seen[tier]:
            continue
        seen[tier].add(gid)
        img = _avatar_static_filename(gi.image_filename) if gi.image_filename else None
        out[tier].append(
            {
                'item_id': gid,
                'name': gi.name,
                'image_url': url_for('static', filename=img) if img else None,
            }
        )
    return out


def _chest_drop_assigned_count(user_id: int, drop_option_id: int) -> int:
    """Сколько раз у пользователя «занят» этот вариант дропа: уже получено + открытые, ещё не использованные сундуки."""
    g = UserChestDropGrant.query.filter_by(user_id=user_id, drop_option_id=drop_option_id).count()
    pending = (
        UserShopPurchase.query.join(ShopItem, UserShopPurchase.shop_item_id == ShopItem.id)
        .filter(
            UserShopPurchase.user_id == user_id,
            UserShopPurchase.chest_drop_option_id == drop_option_id,
            UserShopPurchase.chest_opened_at.isnot(None),
            ShopItem.category == SHOP_CATEGORY_CHEST,
        )
        .count()
    )
    return g + pending


def _roll_shop_chest_drop_option(user_id: int, chest_item: ShopItem) -> ShopChestDropOption | None:
    options = list(chest_item.chest_drop_options or [])
    eligible: list[ShopChestDropOption] = []
    for opt in options:
        mx = max(1, int(opt.max_per_user or 1))
        if _chest_drop_assigned_count(user_id, opt.id) < mx:
            eligible.append(opt)
    if not eligible:
        return None
    weights = [
        CHEST_DROP_CHANCE_WEIGHTS.get(
            (opt.chance_tier or '').strip().lower(),
            CHEST_DROP_CHANCE_WEIGHTS[CHEST_DROP_CHANCE_TIER_HIGH],
        )
        for opt in eligible
    ]
    total = sum(weights)
    if total <= 0:
        return random.choice(eligible)
    r = random.random() * total
    acc = 0.0
    for opt, w in zip(eligible, weights):
        acc += float(w)
        if r <= acc:
            return opt
    return eligible[-1]


def _parse_chest_drop_options_json(raw) -> list[dict]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def _detach_and_delete_shop_chest_drop_options(shop_item_id: int) -> None:
    """Удаляет варианты дропа сундука после очистки ссылок (FK user_chest_drop_grant, user_shop_purchase)."""
    opt_ids = [o.id for o in ShopChestDropOption.query.filter_by(shop_item_id=shop_item_id).all()]
    if opt_ids:
        UserChestDropGrant.query.filter(UserChestDropGrant.drop_option_id.in_(opt_ids)).delete(synchronize_session=False)
        UserShopPurchase.query.filter(UserShopPurchase.chest_drop_option_id.in_(opt_ids)).update(
            {
                UserShopPurchase.chest_drop_option_id: None,
                UserShopPurchase.chest_opened_at: None,
            },
            synchronize_session=False,
        )
    ShopChestDropOption.query.filter_by(shop_item_id=shop_item_id).delete()


def _purge_shop_item_before_delete(shop_item_id: int) -> None:
    """Снимает ссылки и удаляет строки, мешающие удалить товар лавки (инвентарь, баффы, дроп других сундуков)."""
    ShopChestDropOption.query.filter(ShopChestDropOption.grant_shop_item_id == shop_item_id).update(
        {ShopChestDropOption.grant_shop_item_id: None},
        synchronize_session=False,
    )
    _detach_and_delete_shop_chest_drop_options(shop_item_id)
    purchase_ids = [
        row[0]
        for row in db.session.query(UserShopPurchase.id).filter(UserShopPurchase.shop_item_id == shop_item_id).all()
    ]
    if purchase_ids:
        UserEquipment.query.filter(UserEquipment.purchase_id.in_(purchase_ids)).delete(synchronize_session=False)
        PvPDuel.query.filter(PvPDuel.reward_purchase_id.in_(purchase_ids)).update(
            {PvPDuel.reward_purchase_id: None},
            synchronize_session=False,
        )
        UserShopPurchase.query.filter(UserShopPurchase.id.in_(purchase_ids)).delete(synchronize_session=False)
    ActiveItemBuff.query.filter_by(shop_item_id=shop_item_id).delete(synchronize_session=False)
    DemogorgonArmy.query.filter(DemogorgonArmy.shop_item_id == shop_item_id).update(
        {DemogorgonArmy.shop_item_id: None},
        synchronize_session=False,
    )
    ShopItemEffect.query.filter_by(shop_item_id=shop_item_id).delete(synchronize_session=False)


def _replace_shop_chest_drop_options(shop_item_id: int, rows: list[dict]) -> None:
    _detach_and_delete_shop_chest_drop_options(shop_item_id)
    sort_i = 0
    for row in rows:
        title = (row.get('title') or '').strip() or None
        description = (row.get('description') or '').strip() or None
        if not title and not description:
            continue
        gid = None
        raw_gid = row.get('grant_shop_item_id')
        if raw_gid not in (None, '', 0, '0'):
            try:
                gid = int(raw_gid)
            except (TypeError, ValueError):
                gid = None
        if gid is not None and (gid <= 0 or gid == shop_item_id):
            gid = None
        if gid is not None:
            grant_it = db.session.get(ShopItem, gid)
            if (
                not grant_it
                or grant_it.shop_context != SHOP_CONTEXT_TERRITORY
                or grant_it.category == SHOP_CATEGORY_CHEST
            ):
                gid = None
        tier = (row.get('chance_tier') or CHEST_DROP_CHANCE_TIER_HIGH).strip().lower()
        if tier not in CHEST_DROP_CHANCE_WEIGHTS:
            tier = CHEST_DROP_CHANCE_TIER_HIGH
        try:
            mx = int(row.get('max_per_user') or 1)
        except (TypeError, ValueError):
            mx = 1
        mx = max(1, mx)
        sort_i += 1
        try:
            so = int(row.get('sort_order') or sort_i)
        except (TypeError, ValueError):
            so = sort_i
        db.session.add(
            ShopChestDropOption(
                shop_item_id=shop_item_id,
                title=title,
                description=description,
                chance_tier=tier,
                max_per_user=mx,
                grant_shop_item_id=gid,
                sort_order=so,
            )
        )


def _active_buffs_query(user_id=None, clan_id=None, region_index=None):
    """Базовый запрос активных баффов по одному из критериев (все ещё действующие по времени)."""
    now = datetime.now()
    q = ActiveItemBuff.query
    if user_id is not None:
        q = q.filter(ActiveItemBuff.user_id == user_id)
    if clan_id is not None:
        q = q.filter(ActiveItemBuff.clan_id == clan_id)
    if region_index is not None:
        q = q.filter(ActiveItemBuff.region_index == region_index)
    return q


def _is_buff_effect_active(effect, used_at, one_shot, now):
    """Эффект активен, если: разовый ещё не использован; с длительностью — used_at + duration >= now."""
    if one_shot:
        return True
    if effect.duration_minutes is None:
        return True
    from datetime import timedelta
    expires = used_at + timedelta(minutes=effect.duration_minutes)
    return now <= expires


def _territory_shop_buff_still_active(buff, now):
    """Запись active_item_buff ещё действует (таймер) или ждёт разового срабатывания в бою."""
    item = buff.shop_item
    if not item:
        return False
    effects = list(item.effects)
    if not effects:
        return False
    if buff.one_shot:
        return True
    max_end = None
    for e in effects:
        if e.duration_minutes is not None:
            end = buff.used_at + timedelta(minutes=e.duration_minutes)
            if max_end is None or end > max_end:
                max_end = end
    if max_end is None:
        return True
    return now <= max_end


def _single_buff_to_display(b, now):
    """Один активный бафф в формат для отображения или None (если не подходит по длительности)."""
    from datetime import timedelta
    item = b.shop_item
    if not item:
        return None
    max_end = None
    has_duration = False
    for e in item.effects:
        if e.duration_minutes is not None:
            has_duration = True
            end = b.used_at + timedelta(minutes=e.duration_minutes)
            if max_end is None or end > max_end:
                max_end = end
    if b.one_shot and not has_duration:
        max_end = None
    if max_end is None or now > max_end:
        return None
    static_path = _avatar_static_filename(item.image_filename) if item.image_filename else None
    image_url = url_for('static', filename=static_path, _external=True) if static_path else None
    used_iso = b.used_at.isoformat() if b.used_at else None
    expires_iso = max_end.isoformat() if max_end else None
    used_display = b.used_at.strftime('%d.%m.%Y %H:%M') if b.used_at else None
    expires_display = max_end.strftime('%d.%m.%Y %H:%M') if max_end else None
    return {
        'id': b.id,
        'shop_item_id': item.id,
        'name': item.name,
        'description': item.description or '',
        'image_url': image_url,
        'used_at': used_iso,
        'expires_at': expires_iso,
        'used_at_display': used_display,
        'expires_at_display': expires_display,
        'one_shot': b.one_shot,
    }


def get_active_buffs_for_display(user_id=None, clan_id=None, region_index=None):
    """Список активных баффов для отображения (название, иконка, время использования, макс. время окончания).
    Возвращаются только баффы с длительностью действия (для отображения иконок на странице битвы)."""
    now = datetime.now()
    rows = _active_buffs_query(user_id=user_id, clan_id=clan_id, region_index=region_index).all()
    out = []
    for b in rows:
        d = _single_buff_to_display(b, now)
        if d:
            out.append(d)
    return out


def get_active_buffs_for_display_by_regions(region_indices):
    """Загрузить баффы по областям одним запросом. Возвращает dict: region_index -> список баффов для отображения."""
    if not region_indices:
        return {}
    now = datetime.now()
    rows = ActiveItemBuff.query.filter(
        ActiveItemBuff.region_index.in_(region_indices)
    ).all()
    by_region = {i: [] for i in region_indices}
    for b in rows:
        d = _single_buff_to_display(b, now)
        if d and b.region_index is not None:
            by_region.setdefault(b.region_index, []).append(d)
    return by_region


def _get_equipment_bonuses(user_id: int | None):
    """
    Суммарные бонусы от надетого снаряжения для пользователя.
    Возвращает dict с ключами:
      damage_add, defense_add, max_energy_add (абсолютные значения),
      xp_pct, nums_pct (суммарные проценты).
    """
    result = {
        'damage_add': 0.0,
        'defense_add': 0.0,
        'max_energy_add': 0.0,
        'xp_pct': 0.0,
        'nums_pct': 0.0,
    }
    if not user_id:
        return result
    # Явно подтягиваем покупку в том же запросе, чтобы weapon_enchant_level всегда совпадал с БД
    # (при только join() связь ue.purchase может догружаться отдельным SELECT).
    rows = (
        db.session.query(UserEquipment, UserShopPurchase, ShopItem)
        .select_from(UserEquipment)
        .join(UserShopPurchase, UserEquipment.purchase_id == UserShopPurchase.id)
        .join(ShopItem, UserShopPurchase.shop_item_id == ShopItem.id)
        .filter(
            UserEquipment.user_id == user_id,
            ShopItem.category == SHOP_CATEGORY_EQUIPMENT,
        )
        .all()
    )
    for _ue, purchase, item in rows:
        if not item:
            continue
        is_wpn = (item.equipment_slot or '').strip().lower() == 'weapon' and purchase is not None
        w_lv = _weapon_enchant_level_clamped(getattr(purchase, 'weapon_enchant_level', 0)) if is_wpn else 0
        for e in item.effects:
            raw = float(e.percent_change or 0)
            if is_wpn:
                val = _weapon_enchant_effective_effect_value(raw, w_lv)
            else:
                val = raw
            if e.effect_type == 'damage':
                result['damage_add'] += val
            elif e.effect_type == 'defense':
                result['defense_add'] += val
            elif e.effect_type == 'max_energy':
                result['max_energy_add'] += val
            elif e.effect_type == 'xp_reward':
                result['xp_pct'] += val
            elif e.effect_type == 'nums_reward':
                result['nums_pct'] += val
    return result


def _get_ability_bonuses(user_id):
    """Суммарные бонусы от дерева умений (только выбранный класс)."""
    try:
        from abilities import aggregate_ability_bonuses, get_user_ability_class
        chosen = get_user_ability_class(User.query.get(user_id))
        return aggregate_ability_bonuses(user_id=user_id, chosen_class=chosen)
    except Exception:
        return {
            'damage_add': 0, 'defense_add': 0, 'max_energy_add': 0,
            'damage_pct': 0.0, 'defense_pct': 0.0,
            'xp_reward_pct': 0.0, 'nums_reward_pct': 0.0,
            'pvp_damage_pct': 0.0, 'pvp_damage_add': 0, 'pvp_hp_add': 0,
            'pvp_hp_pct': 0.0,
        }


def _get_multipliers_for_action(user_id, clan_id, region_index, is_attack):
    """
    Суммарные множители (1 + sum(percent/100)) по типам эффектов для одного действия.
    user_id, clan_id — для личных/клановых баффов; region_index — для баффов области.
    is_attack: True = атака чужой области (damage), False = защита своей (defense).
    Возвращает dict: damage_pct, defense_pct, xp_reward_pct, nums_reward_pct (суммы процентов).
    """
    now = datetime.now()
    damage_pct = 0.0
    defense_pct = 0.0
    xp_reward_pct = 0.0
    nums_reward_pct = 0.0

    def apply_effects(buff):
        nonlocal damage_pct, defense_pct, xp_reward_pct, nums_reward_pct
        item = buff.shop_item
        if not item:
            return
        for e in item.effects:
            if not _is_buff_effect_active(e, buff.used_at, buff.one_shot, now):
                continue
            pct = e.percent_change or 0
            if item.category == SHOP_CATEGORY_CURSE and pct > 0:
                pct = -pct
            elif item.category == SHOP_CATEGORY_ENHANCEMENT and pct < 0:
                pct = -pct
            if e.effect_type == 'damage':
                damage_pct += pct
            elif e.effect_type == 'defense':
                defense_pct += pct
            elif e.effect_type == 'xp_reward':
                xp_reward_pct += pct
            elif e.effect_type == 'nums_reward':
                nums_reward_pct += pct

    # Личные и клановые баффы (для текущего пользователя)
    if user_id is not None:
        for b in _active_buffs_query(user_id=user_id).all():
            apply_effects(b)
        if clan_id is not None:
            for b in _active_buffs_query(clan_id=clan_id).all():
                apply_effects(b)
    # Баффы области
    if region_index is not None:
        for b in _active_buffs_query(region_index=region_index).all():
            apply_effects(b)

    # Постоянные бонусы от снаряжения (category=equipment) к опыту и Нумам
    if user_id is not None:
        eq = _get_equipment_bonuses(user_id)
        if isinstance(eq, dict):
            xp_reward_pct += eq.get('xp_pct', 0.0) or 0.0
            nums_reward_pct += eq.get('nums_pct', 0.0) or 0.0
        ab = _get_ability_bonuses(user_id)
        if isinstance(ab, dict):
            damage_pct += ab.get('damage_pct', 0.0) or 0.0
            defense_pct += ab.get('defense_pct', 0.0) or 0.0
            xp_reward_pct += ab.get('xp_reward_pct', 0.0) or 0.0
            nums_reward_pct += ab.get('nums_reward_pct', 0.0) or 0.0

    try:
        from territory_events import apply_world_event_multipliers
        damage_pct, defense_pct, xp_reward_pct, nums_reward_pct = apply_world_event_multipliers(
            clan_id, region_index, is_attack, damage_pct, defense_pct, xp_reward_pct, nums_reward_pct
        )
    except Exception:
        logger.exception('Не удалось применить модификаторы мировых событий')

    return {
        'damage_pct': damage_pct,
        'defense_pct': defense_pct,
        'xp_reward_pct': xp_reward_pct,
        'nums_reward_pct': nums_reward_pct,
    }


def _consume_one_shot_buffs(user_id, clan_id, region_index):
    """Удалить разовые баффы после применения действия (вызывать после применения урона/опыта/нумов)."""
    q = _active_buffs_query(user_id=user_id, clan_id=clan_id, region_index=region_index).filter(ActiveItemBuff.one_shot == True)
    for b in q.all():
        db.session.delete(b)


# Порядок грейдов снаряжения для сортировки в лавке (d → c → b → a → s)
SHOP_EQUIPMENT_GRADE_ORDER = {'d': 0, 'c': 1, 'b': 2, 'a': 3, 's': 4}


def _shop_enhancement_curse_price_multiplier(level):
    """Множитель цены для товаров усиления и проклятий от уровня: <=10 → 1, <=15 → 2, >15 → 3."""
    if level <= 10:
        return 1
    if level <= 15:
        return 2
    return 3


def _shop_item_effective_price(item, level):
    """Цена товара с учётом уровня: для enhancement/curse — базовая цена * множитель уровня."""
    if item.category not in (SHOP_CATEGORY_ENHANCEMENT, SHOP_CATEGORY_CURSE):
        return item.price or 0
    return (item.price or 0) * _shop_enhancement_curse_price_multiplier(level or 1)


@app.route('/api/shop/items')
@login_required
def api_shop_items():
    """Список товаров лавки по категориям (для блока «Лавка предметов» в битве за территорию). Снаряжение отсортировано по грейду (d, c, b, a, s). Цена усиления/проклятий зависит от уровня."""
    items = ShopItem.query.filter_by(shop_context=SHOP_CONTEXT_TERRITORY).order_by(ShopItem.category, ShopItem.sort_order, ShopItem.id).all()
    by_category = {'enhancement': [], 'curse': [], 'equipment': [], 'special': [], 'chest': []}
    level = current_user.level or 1
    eq_items = []
    for item in items:
        if item.category == SHOP_CATEGORY_EQUIPMENT:
            eq_items.append(item)
        elif item.category == SHOP_CATEGORY_SPECIAL:
            by_category.setdefault('special', []).append(_shop_item_to_dict(item))
        elif item.category == SHOP_CATEGORY_CHEST:
            by_category.setdefault('chest', []).append(_shop_item_to_dict(item))
        else:
            d = _shop_item_to_dict(item)
            if item.category in (SHOP_CATEGORY_ENHANCEMENT, SHOP_CATEGORY_CURSE):
                d['price'] = _shop_item_effective_price(item, level)
            by_category.setdefault(item.category, []).append(d)
    # Снаряжение: сортировка по грейду (d, c, b, a, s), затем sort_order, id
    eq_items_sorted = sorted(
        eq_items,
        key=lambda i: (
            SHOP_EQUIPMENT_GRADE_ORDER.get((i.grade or '').strip().lower(), 99),
            i.sort_order,
            i.id,
        ),
    )
    by_category['equipment'] = [_shop_item_to_dict(i) for i in eq_items_sorted]
    return jsonify({'success': True, 'items': by_category})


@app.route('/api/shop/item/<int:item_id>')
@login_required
def api_shop_item_detail(item_id):
    """Один товар для модалки (с эффектами для отображения). Только лавка территории. Цена усиления/проклятий — по уровню."""
    item = db.session.get(ShopItem, item_id)
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Товар не найден'}), 404
    d = _shop_item_to_dict(item, include_effects=True)
    if item.category in (SHOP_CATEGORY_ENHANCEMENT, SHOP_CATEGORY_CURSE):
        d['price'] = _shop_item_effective_price(item, current_user.level or 1)
    # Полный JSON вариантов дропа в лавке не отдаём; только превью иконок по шансам
    if item.category == SHOP_CATEGORY_CHEST:
        d.pop('chest_drop_options', None)
        d['chest_drop_icons_by_tier'] = _chest_drop_icons_by_tier(item)
    return jsonify({'success': True, 'item': d})


@app.route('/api/shop/purchase', methods=['POST'])
@login_required
def api_shop_purchase():
    """Покупка товара за Нумы. Для усиления и проклятий цена зависит от уровня."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or {}
    item_id = data.get('item_id')
    if not item_id:
        return jsonify({'success': False, 'error': 'Укажите item_id'}), 400
    item = db.session.get(ShopItem, item_id)
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Товар не найден'}), 404
    price = _shop_item_effective_price(item, current_user.level or 1)
    balance = current_user.nums_balance or 0
    if balance < price:
        return jsonify({'success': False, 'error': 'Недостаточно Нумов', 'balance': balance, 'price': price}), 400
    current_user.nums_balance = balance - price
    purchase = UserShopPurchase(user_id=current_user.id, shop_item_id=item.id)
    db.session.add(purchase)
    from achievements import increment_counter, COUNTER_NUMS_SPENT
    increment_counter(current_user.id, COUNTER_NUMS_SPENT, price)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'balance': current_user.nums_balance,
        'purchase_id': purchase.id,
        'newly_unlocked': newly,
    })


@app.route('/api/nums/transfer', methods=['POST'])
@login_required
def api_nums_transfer():
    """Перевести Нумы другому пользователю по логину (username)."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or {}
    username_raw = (data.get('username') or data.get('recipient_username') or '').strip()
    if not username_raw:
        return jsonify({'success': False, 'error': 'Укажите логин получателя (username)'}), 400
    try:
        amount = int(data.get('amount') or 0)
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        return jsonify({'success': False, 'error': 'Укажите сумму больше нуля'}), 400
    recipient = User.query.filter(func.lower(User.username) == username_raw.lower()).first()
    if not recipient:
        return jsonify({'success': False, 'error': 'Пользователь с таким логином не найден'}), 404
    if recipient.id == current_user.id:
        return jsonify({'success': False, 'error': 'Нельзя перевести Нумы себе'}), 400
    balance = current_user.nums_balance or 0
    if balance < amount:
        return jsonify({'success': False, 'error': 'Недостаточно Нумов', 'balance': balance}), 400
    current_user.nums_balance = balance - amount
    recipient.nums_balance = (recipient.nums_balance or 0) + amount
    from achievements import increment_counter, COUNTER_NUMS_TRANSFERRED
    increment_counter(current_user.id, COUNTER_NUMS_TRANSFERRED, amount)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'balance': current_user.nums_balance,
        'recipient_name': recipient.character_name or recipient.username,
        'newly_unlocked': newly,
    })


@app.route('/api/cabinet/inventory')
@login_required
def api_cabinet_inventory():
    """Список купленных товаров лавки территории (инвентарь)."""
    purchases = (
        UserShopPurchase.query.filter(
            UserShopPurchase.user_id == current_user.id
        )
        .join(ShopItem, UserShopPurchase.shop_item_id == ShopItem.id)
        .filter(ShopItem.shop_context == SHOP_CONTEXT_TERRITORY)
        .options(
            joinedload(UserShopPurchase.shop_item)
            .joinedload(ShopItem.chest_drop_options)
            .joinedload(ShopChestDropOption.grant_shop_item)
        )
        .order_by(UserShopPurchase.purchased_at.desc())
        .all()
    )
    out = []
    equipped = {
        e.purchase_id: e.slot
        for e in UserEquipment.query.filter(UserEquipment.user_id == current_user.id).all()
    }
    for p in purchases:
        w_ench = _weapon_enchant_level_clamped(getattr(p, 'weapon_enchant_level', 0))
        row = {
            'id': p.id,
            'item_id': p.shop_item_id,
            'name': p.shop_item.name,
            'image_url': url_for('static', filename=_avatar_static_filename(p.shop_item.image_filename)) if p.shop_item.image_filename else None,
            'purchased_at': p.purchased_at.isoformat() if p.purchased_at else None,
            'category': p.shop_item.category,
            'equipment_slot': p.shop_item.equipment_slot,
            'grade': (p.shop_item.grade or '').strip().lower() or None,
            'equipped_slot': equipped.get(p.id),
            'special_type': (p.shop_item.special_type or '').strip().lower() if getattr(p.shop_item, 'special_type', None) else None,
            'weapon_enchant_level': w_ench if p.shop_item.category == SHOP_CATEGORY_EQUIPMENT else 0,
            'enchant_overlay_url': (
                _weapon_enchant_overlay_url(w_ench)
                if p.shop_item.category == SHOP_CATEGORY_EQUIPMENT
                and (p.shop_item.equipment_slot or '').strip().lower() == 'weapon'
                and w_ench > 0
                else None
            ),
        }
        if p.shop_item.category == SHOP_CATEGORY_CHEST:
            opened = bool(p.chest_opened_at)
            row['chest_opened'] = opened
            row['item_description'] = (p.shop_item.description or '').strip()
            row['chest_type'] = (p.shop_item.chest_type or CHEST_TYPE_NORMAL).strip().lower()
            row['chest_drop_icons_by_tier'] = _chest_drop_icons_by_tier(p.shop_item)
            if opened and p.chest_drop_option:
                opt = p.chest_drop_option
                row['chest_drop_title'] = (opt.title or '').strip() or None
                row['chest_drop_description'] = (getattr(opt, 'description', None) or '').strip() or None
                row['chest_drop_display'] = _chest_drop_player_label(opt)
                row['chest_drop_max'] = int(opt.max_per_user or 1)
                # Сколько раз уже забрали этот вариант дропа (после «Использовать»)
                row['chest_times_received'] = UserChestDropGrant.query.filter_by(
                    user_id=current_user.id, drop_option_id=p.chest_drop_option_id
                ).count()
                gi = opt.grant_shop_item
                row['chest_grant_item_name'] = gi.name if gi else ''
                row['chest_has_grant_item'] = bool(opt.grant_shop_item_id)
                row['chest_grant_image_url'] = (
                    url_for('static', filename=_avatar_static_filename(gi.image_filename))
                    if gi and gi.image_filename
                    else None
                )
                open_fn = getattr(p.shop_item, 'chest_image_open_filename', None)
                if open_fn:
                    row['image_url'] = url_for('static', filename=_avatar_static_filename(open_fn))
            else:
                row['chest_drop_title'] = None
        out.append(row)
    return jsonify({'success': True, 'inventory': out})


@app.route('/api/cabinet/equipment/state')
@login_required
def api_cabinet_equipment_state():
    """Текущее надетое снаряжение пользователя и итоговые характеристики."""
    slots: dict[str, dict] = {}
    rows = (
        UserEquipment.query
        .join(UserShopPurchase, UserEquipment.purchase_id == UserShopPurchase.id)
        .join(ShopItem, UserShopPurchase.shop_item_id == ShopItem.id)
        .filter(
            UserEquipment.user_id == current_user.id,
            ShopItem.category == SHOP_CATEGORY_EQUIPMENT,
        )
        .all()
    )
    for ue in rows:
        item = ue.purchase.shop_item if ue.purchase else None
        if not item:
            continue
        static_path = _avatar_static_filename(item.image_filename) if item.image_filename else None
        pur = ue.purchase
        wlv = _weapon_enchant_level_clamped(getattr(pur, 'weapon_enchant_level', 0)) if pur else 0
        is_weapon = (item.equipment_slot or '').strip().lower() == 'weapon'
        slots[ue.slot] = {
            'purchase_id': ue.purchase_id,
            'item_id': item.id,
            'name': item.name,
            'image_url': url_for('static', filename=static_path) if static_path else None,
            'weapon_enchant_level': wlv if is_weapon else 0,
            'enchant_overlay_url': _weapon_enchant_overlay_url(wlv) if is_weapon and wlv > 0 else None,
        }
    bonuses = _get_equipment_bonuses(current_user.id)
    return jsonify({
        'success': True,
        'slots': slots,
        'stats': {
            'damage': current_user.damage,
            'defense': current_user.defense,
            'max_energy': current_user.energy,
            'current_energy': current_user.current_energy_value,
            'xp_bonus_pct': bonuses.get('xp_pct', 0.0) if isinstance(bonuses, dict) else 0.0,
            'nums_bonus_pct': bonuses.get('nums_pct', 0.0) if isinstance(bonuses, dict) else 0.0,
        },
    })


@app.route('/api/cabinet/equipment/equip', methods=['POST'])
@login_required
def api_cabinet_equipment_equip():
    """Надеть предмет снаряжения в указанный слот."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or {}
    purchase_id = data.get('purchase_id')
    slot = (data.get('slot') or '').strip().lower()
    valid_slots = {'helmet', 'chest', 'pants', 'gloves', 'boots', 'weapon_main', 'weapon_off'}
    if not purchase_id or slot not in valid_slots:
        return jsonify({'success': False, 'error': 'Неверные данные'}), 400
    purchase = UserShopPurchase.query.filter_by(id=purchase_id, user_id=current_user.id).first()
    if not purchase:
        return jsonify({'success': False, 'error': 'Покупка не найдена'}), 404
    item = purchase.shop_item
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY or item.category != SHOP_CATEGORY_EQUIPMENT:
        return jsonify({'success': False, 'error': 'Это не предмет снаряжения'}), 400
    equip_type = (item.equipment_slot or '').strip().lower()
    if equip_type not in ('helmet', 'chest', 'pants', 'gloves', 'boots', 'weapon'):
        return jsonify({'success': False, 'error': 'У предмета не задан слот снаряжения'}), 400
    # Проверяем совместимость типа и слота
    if equip_type == 'weapon':
        if slot not in ('weapon_main', 'weapon_off'):
            return jsonify({'success': False, 'error': 'Это оружие. Его можно надеть только в слоты оружия.'}), 400
    else:
        if slot != equip_type:
            return jsonify({'success': False, 'error': 'Этот предмет нельзя надеть в выбранный слот.'}), 400
    # Нельзя надеть один и тот же предмет в два слота
    existing_for_purchase = UserEquipment.query.filter_by(purchase_id=purchase.id).first()
    if existing_for_purchase:
        # При переносе уже надетого предмета тоже освобождаем целевой слот (иначе два purchase_id в одном slot)
        for prev in (
            UserEquipment.query.filter(
                UserEquipment.user_id == current_user.id,
                UserEquipment.slot == slot,
                UserEquipment.purchase_id != purchase.id,
            ).all()
        ):
            db.session.delete(prev)
        existing_for_purchase.slot = slot
    else:
        # Снимаем предыдущий предмет из этого слота (если был)
        prev = UserEquipment.query.filter_by(user_id=current_user.id, slot=slot).first()
        if prev:
            db.session.delete(prev)
        db.session.add(UserEquipment(user_id=current_user.id, purchase_id=purchase.id, slot=slot))
    from achievements import increment_counter, COUNTER_EQUIP_ACTIONS
    increment_counter(current_user.id, COUNTER_EQUIP_ACTIONS)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return api_cabinet_equipment_state()


@app.route('/api/cabinet/equipment/unequip', methods=['POST'])
@login_required
def api_cabinet_equipment_unequip():
    """Снять предмет снаряжения из указанного слота."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or {}
    purchase_id = data.get('purchase_id')
    slot = (data.get('slot') or '').strip().lower()
    q = UserEquipment.query.filter(UserEquipment.user_id == current_user.id)
    if purchase_id:
        q = q.filter(UserEquipment.purchase_id == purchase_id)
    if slot:
        q = q.filter(UserEquipment.slot == slot)
    removed_any = False
    for ue in q.all():
        db.session.delete(ue)
        removed_any = True
    if removed_any:
        # Если макс. энергия уменьшилась, текущую энергию не увеличиваем, но можно скорректировать сверху
        current_user.ensure_energy_refill()
        if current_user.current_energy is not None and current_user.current_energy > current_user.energy:
            current_user.current_energy = current_user.energy
    db.session.commit()
    return api_cabinet_equipment_state()


@app.route('/api/cabinet/inventory/<int:purchase_id>/sell', methods=['POST'])
@login_required
def api_cabinet_inventory_sell(purchase_id):
    """Продать предмет из инвентаря за 50% цены."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    purchase = UserShopPurchase.query.filter_by(id=purchase_id, user_id=current_user.id).first()
    if not purchase:
        return jsonify({'success': False, 'error': 'Покупка не найдена'}), 404
    item = purchase.shop_item
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Предмет не найден'}), 404
    if item.category == SHOP_CATEGORY_CHEST and purchase.chest_opened_at:
        return jsonify({'success': False, 'error': 'Открытый сундук нельзя продать. Используйте дроп или оставьте в инвентаре.'}), 400
    # Если предмет надет, снимаем его
    removed_any = False
    for ue in UserEquipment.query.filter_by(user_id=current_user.id, purchase_id=purchase.id).all():
        db.session.delete(ue)
        removed_any = True
    # Если максимальная энергия уменьшилась из-за снятого предмета — подрежем текущую до нового максимума
    if removed_any:
        current_user.ensure_energy_refill()
        if current_user.current_energy is not None and current_user.current_energy > current_user.energy:
            current_user.current_energy = current_user.energy

    price = item.price or 0
    refund = max(0, int(price // 2))
    current_user.nums_balance = (current_user.nums_balance or 0) + refund
    db.session.delete(purchase)
    from achievements import increment_counter, COUNTER_ITEMS_SOLD
    increment_counter(current_user.id, COUNTER_ITEMS_SOLD)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'balance': current_user.nums_balance,
        'refund': refund,
        'newly_unlocked': newly,
    })


@app.route('/api/cabinet/inventory/<int:purchase_id>/use', methods=['POST'])
@login_required
def api_cabinet_inventory_use(purchase_id):
    """Использовать предмет из инвентаря. Для предметов «на область» в body передать region_index."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    purchase = UserShopPurchase.query.filter_by(id=purchase_id, user_id=current_user.id).first()
    if not purchase:
        return jsonify({'success': False, 'error': 'Покупка не найдена'}), 404
    item = purchase.shop_item
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Предмет не найден'}), 404
    if item.category == SHOP_CATEGORY_CHEST:
        return jsonify({'success': False, 'error': 'Сундук открывается отдельной кнопкой в инвентаре.'}), 400
    # Особые предметы обрабатываются отдельной логикой
    if item.category == SHOP_CATEGORY_SPECIAL:
        if (item.special_type or '').strip().lower() == SPECIAL_TYPE_WEAPON_ENCHANT_SCROLL:
            return jsonify({
                'success': True,
                'client_action': 'weapon_enchant',
                'scroll_purchase_id': purchase.id,
            })
        return _use_special_shop_item(purchase, item)
    effects = list(item.effects)
    if not effects:
        from achievements import increment_counter, COUNTER_ITEMS_USED
        increment_counter(current_user.id, COUNTER_ITEMS_USED)
        newly = _check_achievements(current_user.id)
        db.session.delete(purchase)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Предмет использован', 'newly_unlocked': newly})

    data = request.get_json() or {}
    targets = {e.target for e in effects if e.target}
    region_index = data.get('region_index')
    data_clan_id = data.get('clan_id')
    if SHOP_EFFECT_TARGET_REGION in targets:
        if region_index is None:
            return jsonify({'success': False, 'error': 'Укажите область (region_index) для применения'}), 400
        region_index = int(region_index)
        if TerritoryRegionConfig.query.filter_by(region_index=region_index).first() is None:
            return jsonify({'success': False, 'error': 'Область не найдена'}), 400
    if SHOP_EFFECT_TARGET_CLAN in targets:
        if data_clan_id is None:
            return jsonify({'success': False, 'error': 'Укажите клан (clan_id) для применения'}), 400
        clan_id = int(data_clan_id)
        if Clan.query.get(clan_id) is None:
            return jsonify({'success': False, 'error': 'Клан не найден'}), 400
        # Разрешено применять на любой выбранный клан (свой или чужой)
    else:
        clan_id = None

    # Определяем одну запись баффа: личное, клан или область
    user_id = None
    reg_idx = None
    if SHOP_EFFECT_TARGET_REGION in targets:
        reg_idx = region_index
    elif SHOP_EFFECT_TARGET_CLAN in targets:
        pass
    else:
        user_id = current_user.id

    # Разовые (без длительности) = one_shot: сработает один раз при следующем действии
    has_duration = any(e.duration_minutes is not None for e in effects)
    one_shot = not has_duration

    # Один и тот же бафф/дебафф нельзя наложить дважды на одну цель (себя / клан / область).
    # Мгновенный предмет — у эффектов не задано время действия (duration_minutes), дубликаты разрешены.
    if has_duration:
        now = datetime.now()
        for b in ActiveItemBuff.query.filter_by(
            shop_item_id=item.id,
            user_id=user_id,
            clan_id=clan_id,
            region_index=reg_idx,
        ).all():
            if _territory_shop_buff_still_active(b, now):
                return jsonify({
                    'success': False,
                    'error': (
                        'Этот предмет уже действует на выбранную цель. '
                        'Дождитесь окончания эффекта или выберите другую цель.'
                    ),
                }), 400

    # Мгновенные эффекты при использовании (улучшения — плюс, проклятия — минус)
    for e in effects:
        if e.effect_type == 'current_energy' and (e.target == SHOP_EFFECT_TARGET_SELF or not e.target):
            current_user.ensure_energy_refill()
            max_e = current_user.energy
            cur = current_user.current_energy if current_user.current_energy is not None else max_e
            pct = e.percent_change or 0
            if item.category == SHOP_CATEGORY_CURSE and pct > 0:
                pct = -pct
            elif item.category == SHOP_CATEGORY_ENHANCEMENT and pct < 0:
                pct = -pct
            add = int(max_e * pct / 100)
            current_user.current_energy = min(max_e, max(0, cur + add))
        elif e.effect_type == 'current_energy' and e.target == SHOP_EFFECT_TARGET_CLAN and clan_id:
            for u in User.query.filter_by(clan_id=clan_id).all():
                u.ensure_energy_refill()
                max_e = u.energy
                cur = u.current_energy if u.current_energy is not None else max_e
                pct = e.percent_change or 0
                if item.category == SHOP_CATEGORY_CURSE and pct > 0:
                    pct = -pct
                elif item.category == SHOP_CATEGORY_ENHANCEMENT and pct < 0:
                    pct = -pct
                add = int(max_e * pct / 100)
                u.current_energy = min(max_e, max(0, cur + add))

    buff = ActiveItemBuff(
        user_id=user_id,
        clan_id=clan_id,
        region_index=reg_idx,
        shop_item_id=item.id,
        used_at=datetime.now(),
        one_shot=one_shot,
    )
    db.session.add(buff)
    db.session.delete(purchase)
    from achievements import increment_counter, COUNTER_ITEMS_USED, COUNTER_BUFFS_APPLIED
    increment_counter(current_user.id, COUNTER_ITEMS_USED)
    increment_counter(current_user.id, COUNTER_BUFFS_APPLIED)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': 'Предмет использован',
        'buff_id': buff.id,
        'one_shot': one_shot,
        'newly_unlocked': newly,
    })


@app.route('/api/cabinet/inventory/enchant-weapon', methods=['POST'])
@login_required
def api_cabinet_inventory_enchant_weapon():
    """Потратить свиток заточки (special) и попытаться повысить уровень заточки оружия (покупка equipment, слот weapon)."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    data = request.get_json() or {}
    try:
        scroll_pid = int(data.get('scroll_purchase_id') or 0)
        weapon_pid = int(data.get('weapon_purchase_id') or 0)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректные данные'}), 400
    if not scroll_pid or not weapon_pid:
        return jsonify({'success': False, 'error': 'Укажите свиток и оружие'}), 400
    if scroll_pid == weapon_pid:
        return jsonify({'success': False, 'error': 'Нельзя выбрать один и тот же предмет'}), 400

    scroll_p = UserShopPurchase.query.filter_by(id=scroll_pid, user_id=current_user.id).first()
    weapon_p = UserShopPurchase.query.filter_by(id=weapon_pid, user_id=current_user.id).first()
    if not scroll_p or not weapon_p:
        return jsonify({'success': False, 'error': 'Покупка не найдена'}), 404

    scroll_item = scroll_p.shop_item
    weapon_item = weapon_p.shop_item
    if not scroll_item or scroll_item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Свиток не найден'}), 404
    if scroll_item.category != SHOP_CATEGORY_SPECIAL or (scroll_item.special_type or '').strip().lower() != SPECIAL_TYPE_WEAPON_ENCHANT_SCROLL:
        return jsonify({'success': False, 'error': 'Это не свиток заточки оружия'}), 400

    if not weapon_item or weapon_item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Оружие не найдено'}), 404
    if weapon_item.category != SHOP_CATEGORY_EQUIPMENT or (weapon_item.equipment_slot or '').strip().lower() != 'weapon':
        return jsonify({'success': False, 'error': 'Можно заточить только оружие из инвентаря'}), 400

    cur_lv = _weapon_enchant_level_clamped(getattr(weapon_p, 'weapon_enchant_level', 0))
    if cur_lv >= 20:
        return jsonify({'success': False, 'error': 'Оружие уже максимально заточено (+20)'}), 400

    chance = _weapon_enchant_success_chance_before_attempt(cur_lv)
    roll = random.random()
    success = roll < chance

    if success:
        weapon_p.weapon_enchant_level = cur_lv + 1
        db.session.delete(scroll_p)
        from achievements import set_counter_max, COUNTER_WEAPON_ENCHANT_MAX
        set_counter_max(current_user.id, COUNTER_WEAPON_ENCHANT_MAX, cur_lv + 1)
        newly = _check_achievements(current_user.id)
        db.session.commit()
        return jsonify({
            'success': True,
            'enchant_success': True,
            'new_level': cur_lv + 1,
            'previous_level': cur_lv,
            'weapon_name': weapon_item.name or 'Оружие',
            'enchant_overlay_url': _weapon_enchant_overlay_url(cur_lv + 1),
            'message': (
                f'Оружие «{weapon_item.name or "Оружие"}»: заточка с +{cur_lv} до +{cur_lv + 1}. '
                f'Свиток израсходован.'
            ),
            'newly_unlocked': newly,
        })

    new_lv = max(0, cur_lv - 1)
    weapon_p.weapon_enchant_level = new_lv
    wname = weapon_item.name or 'Оружие'
    db.session.delete(scroll_p)
    db.session.commit()
    return jsonify({
        'success': True,
        'enchant_success': False,
        'weapon_destroyed': False,
        'new_level': new_lv,
        'previous_level': cur_lv,
        'weapon_name': wname,
        'enchant_overlay_url': _weapon_enchant_overlay_url(new_lv),
        'message': (
            f'Заточка не удалась. Оружие «{wname}»: уровень снижен с +{cur_lv} до +{new_lv}. '
            f'Свиток израсходован.'
        ),
    })


@app.route('/api/cabinet/inventory/<int:purchase_id>/chest/open', methods=['POST'])
@login_required
def api_cabinet_chest_open(purchase_id):
    """Открыть сундук: серверный розыгрыш дропа, клиент показывает анимацию по типу сундука."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    purchase = UserShopPurchase.query.filter_by(id=purchase_id, user_id=current_user.id).first()
    if not purchase:
        return jsonify({'success': False, 'error': 'Покупка не найдена'}), 404
    item = purchase.shop_item
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY or item.category != SHOP_CATEGORY_CHEST:
        return jsonify({'success': False, 'error': 'Это не сундук'}), 400
    if purchase.chest_opened_at:
        opt = purchase.chest_drop_option
        theme = _chest_animation_theme(item.chest_type)
        gi_open = opt.grant_shop_item if opt else None
        grant_item_image_url = (
            url_for('static', filename=_avatar_static_filename(gi_open.image_filename))
            if gi_open and gi_open.image_filename
            else None
        )
        return jsonify({
            'success': True,
            'already_open': True,
            'animation_theme': theme,
            'drop_title': _chest_drop_player_label(opt),
            'grant_item_name': (gi_open.name if gi_open else ''),
            'grant_item_image_url': grant_item_image_url,
            'max_per_user': int(opt.max_per_user or 1) if opt else 1,
            'times_received': (
                UserChestDropGrant.query.filter_by(
                    user_id=current_user.id, drop_option_id=purchase.chest_drop_option_id
                ).count()
                if purchase.chest_drop_option_id
                else 0
            ),
        })
    chosen = _roll_shop_chest_drop_option(current_user.id, item)
    if chosen is None:
        # Нет доступного дропа: анимация «пустой сундук», покупка снимается с инвентаря
        theme = _chest_animation_theme(item.chest_type)
        db.session.delete(purchase)
        db.session.commit()
        return jsonify({
            'success': True,
            'chest_empty': True,
            'animation_theme': theme,
            'drop_title': 'Сундук оказался пустым.',
        })
    purchase.chest_opened_at = datetime.now()
    purchase.chest_drop_option_id = chosen.id
    from achievements import increment_counter, COUNTER_CHESTS_OPENED
    increment_counter(current_user.id, COUNTER_CHESTS_OPENED)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    theme = _chest_animation_theme(item.chest_type)
    gid = chosen.grant_shop_item_id
    gi = db.session.get(ShopItem, int(gid)) if gid else None
    grant_item_image_url = (
        url_for('static', filename=_avatar_static_filename(gi.image_filename))
        if gi and gi.image_filename
        else None
    )
    return jsonify({
        'success': True,
        'already_open': False,
        'animation_theme': theme,
        'drop_title': _chest_drop_player_label(chosen),
        'grant_item_name': gi.name if gi else '',
        'grant_item_image_url': grant_item_image_url,
        'max_per_user': int(chosen.max_per_user or 1),
        'times_received': UserChestDropGrant.query.filter_by(
            user_id=current_user.id, drop_option_id=chosen.id
        ).count(),
    })


@app.route('/api/cabinet/inventory/<int:purchase_id>/chest/consume', methods=['POST'])
@login_required
def api_cabinet_chest_consume(purchase_id):
    """Забрать награду из открытого сундука: при наличии товара — в инвентарь; иначе только фиксация дропа. Сундук удаляется."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    purchase = UserShopPurchase.query.filter_by(id=purchase_id, user_id=current_user.id).first()
    if not purchase:
        return jsonify({'success': False, 'error': 'Покупка не найдена'}), 404
    item = purchase.shop_item
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY or item.category != SHOP_CATEGORY_CHEST:
        return jsonify({'success': False, 'error': 'Это не сундук'}), 400
    if not purchase.chest_opened_at or not purchase.chest_drop_option_id:
        return jsonify({'success': False, 'error': 'Сначала откройте сундук.'}), 400
    opt = purchase.chest_drop_option
    if not opt:
        return jsonify({'success': False, 'error': 'Вариант дропа не найден'}), 400
    if opt.grant_shop_item_id:
        grant_item = db.session.get(ShopItem, opt.grant_shop_item_id)
        if not grant_item or grant_item.shop_context != SHOP_CONTEXT_TERRITORY:
            return jsonify({'success': False, 'error': 'Награда-товар не найдена или недоступна'}), 400
        if grant_item.category == SHOP_CATEGORY_CHEST:
            return jsonify({'success': False, 'error': 'Нельзя выдавать сундук как награду из сундука'}), 400
    db.session.add(UserChestDropGrant(user_id=current_user.id, drop_option_id=opt.id))
    if opt.grant_shop_item_id:
        db.session.add(UserShopPurchase(user_id=current_user.id, shop_item_id=int(opt.grant_shop_item_id)))
    db.session.delete(purchase)
    db.session.commit()
    if opt.grant_shop_item_id:
        return jsonify({'success': True, 'message': 'Награда добавлена в инвентарь.'})
    return jsonify({
        'success': True,
        'message': 'Сундук убран из инвентаря. Это неигровая награда — детали указаны в описании дропа.',
    })


@app.route('/api/clans')
def api_clans_list():
    """Список кланов для выбора при вступлении"""
    clans = Clan.query.order_by(Clan.name).all()
    return jsonify([c.to_dict() for c in clans])


@app.route('/api/clan/create', methods=['POST'])
@login_required
def api_clan_create():
    """Создать клан (только если пользователь не в клане)"""
    if current_user.clan_id:
        return jsonify({'success': False, 'error': 'Вы уже в клане'}), 400
    data = request.form
    name = (data.get('name') or '').strip()
    color = (data.get('color') or '#6b7280').strip()
    if not name or len(name) < 2:
        return jsonify({'success': False, 'error': 'Название клана должно быть не менее 2 символов'}), 400
    if len(name) > MAX_CLAN_NAME_LENGTH:
        return jsonify({'success': False, 'error': f'Название клана не должно превышать {MAX_CLAN_NAME_LENGTH} символов'}), 400
    if Clan.query.filter_by(name=name).first():
        return jsonify({'success': False, 'error': 'Клан с таким названием уже существует'}), 400
    clan = Clan(name=name, color=color, owner_id=current_user.id)
    db.session.add(clan)
    db.session.flush()
    if 'flag' in request.files:
        f = request.files['flag']
        if f and f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower()
            # При создании клана допускаем только базовые форматы (JPG/PNG), GIF недоступен
            if ext in CLAN_FLAG_BASE_EXTENSIONS:
                folder = os.path.join(app.root_path, app.config['CLAN_FLAG_FOLDER'])
                filename = f'clan_{clan.id}_{secure_filename(f.filename)}'
                f.save(os.path.join(folder, filename))
                clan.flag_filename = f'uploads/clan_flags/{filename}'
    current_user.clan_id = clan.id
    from achievements import increment_counter, COUNTER_CLAN_CREATED, COUNTER_CLAN_JOINED
    increment_counter(current_user.id, COUNTER_CLAN_CREATED)
    increment_counter(current_user.id, COUNTER_CLAN_JOINED)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({'success': True, 'clan': clan.to_dict(), 'newly_unlocked': newly})


@app.route('/api/clan/<int:clan_id>/update', methods=['POST'])
@login_required
def api_clan_update(clan_id):
    """Владелец клана может изменить только эмблему; название клана создатель менять не может."""
    clan = Clan.query.get_or_404(clan_id)
    if clan.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только владелец может редактировать клан'}), 403
    data = request.form
    # Имя клана владелец (создатель) менять не может — не обновляем name
    if 'flag' in request.files:
        f = request.files['flag']
        if f and f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower()
            allowed = False
            if ext in CLAN_FLAG_BASE_EXTENSIONS:
                allowed = True
            elif ext == 'gif' and clan.can_use_gif_flag:
                allowed = True
            if allowed:
                folder = os.path.join(app.root_path, app.config['CLAN_FLAG_FOLDER'])
                os.makedirs(folder, exist_ok=True)
                filename = f'clan_{clan.id}_{secure_filename(f.filename)}'
                f.save(os.path.join(folder, filename))
                clan.flag_filename = f'uploads/clan_flags/{filename}'
    db.session.commit()
    return jsonify({'success': True, 'clan': clan.to_dict()})


@app.route('/api/clan/leave', methods=['POST'])
@login_required
def api_clan_leave():
    """Выйти из клана. Если выходит создатель — клан распускается. Иначе на игрока вешается штраф: 1 час без вступления в клан и заявок."""
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Вы не в клане'}), 400
    clan = current_user.clan_obj
    clan_id = clan.id
    if clan.owner_id == current_user.id:
        # Создатель выходит: исключаем всех участников, затем распускаем клан
        User.query.filter_by(clan_id=clan_id).update({'clan_id': None, 'clan_rank': None})
        TerritoryRegionState.query.filter_by(owner_clan_id=clan_id).update({'owner_clan_id': None, 'strength': 0})
        ClanJoinRequest.query.filter_by(clan_id=clan_id).delete()
        ClanChatMessage.query.filter_by(clan_id=clan_id).delete()
        ActiveItemBuff.query.filter_by(clan_id=clan_id).update({'clan_id': None})
        db.session.delete(clan)
    else:
        current_user.clan_id = None
        current_user.clan_rank = None
        current_user.clan_join_ban_until = datetime.now() + timedelta(hours=USER_CLAN_JOIN_BAN_HOURS)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/clan/join-request', methods=['POST'])
@login_required
def api_clan_join_request():
    """Подать заявку на вступление в клан (только одну активную)"""
    if current_user.clan_id:
        return jsonify({'success': False, 'error': 'Вы уже в клане'}), 400
    now = datetime.now()
    # Снять штраф с пользователя, если время вышло
    if current_user.clan_join_ban_until and now >= current_user.clan_join_ban_until:
        current_user.clan_join_ban_until = None
    if current_user.clan_join_ban_until and now < current_user.clan_join_ban_until:
        return jsonify({
            'success': False,
            'error': 'Штрафное время ещё не прошло. Вы не можете вступать в клан и подавать заявки.',
            # Отправляем локальное время без принудительного UTC-смещения,
            # чтобы клиент просто посчитал разницу относительно своего now().
            'penalty_until': current_user.clan_join_ban_until.isoformat(),
        }), 400
    data = request.get_json() or {}
    clan_id_raw = data.get('clan_id')
    try:
        clan_id = int(clan_id_raw) if clan_id_raw is not None else None
    except (TypeError, ValueError):
        clan_id = None
    if not clan_id:
        return jsonify({'success': False, 'error': 'Укажите clan_id'}), 400
    clan = Clan.query.get(clan_id)
    if not clan:
        return jsonify({'success': False, 'error': 'Клан не найден'}), 404
    existing = ClanJoinRequest.query.filter_by(user_id=current_user.id, status='pending').first()
    if existing:
        return jsonify({'success': False, 'error': 'У вас уже есть активная заявка. Отмените её перед подачей новой.'}), 400
    message = (data.get('message') or '').strip()
    if len(message) > 100:
        return jsonify({'success': False, 'error': 'Сообщение не должно превышать 100 символов'}), 400
    req = ClanJoinRequest(user_id=current_user.id, clan_id=clan_id, status='pending', message=message or None)
    db.session.add(req)
    from achievements import increment_counter, COUNTER_CLAN_APPLICATIONS
    increment_counter(current_user.id, COUNTER_CLAN_APPLICATIONS)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({'success': True, 'newly_unlocked': newly})


@app.route('/api/clan/cancel-request', methods=['POST'])
@login_required
def api_clan_cancel_request():
    """Отменить заявку на вступление"""
    req = ClanJoinRequest.query.filter_by(user_id=current_user.id, status='pending').first()
    if not req:
        return jsonify({'success': False, 'error': 'Нет активной заявки'}), 400
    db.session.delete(req)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/clan/<int:clan_id>/accept/<int:request_id>', methods=['POST'])
@login_required
def api_clan_accept_request(clan_id, request_id):
    """Принять заявку (владелец, Герцог или Маркиз клана)"""
    clan = Clan.query.get_or_404(clan_id)
    user = current_user
    if not user.clan_id or user.clan_id != clan.id:
        return jsonify({'success': False, 'error': 'Вы не состоите в этом клане'}), 403
    if clan.owner_id != user.id and (user.clan_rank or CLAN_RANK_VASSAL) not in (CLAN_RANK_DUKE, CLAN_RANK_MARQUIS):
        return jsonify({'success': False, 'error': 'Недостаточно прав для принятия заявок'}), 403
    # Проверка штрафа клана: в течение CLAN_ACCEPT_BAN_HOURS после исключения нельзя принимать
    now = datetime.now()
    if clan.accept_ban_until and now < clan.accept_ban_until:
        return jsonify({
            'success': False,
            'error': 'Штрафное время ещё не прошло. Приём участников временно недоступен.',
            'penalty_until': clan.accept_ban_until.isoformat(),
        }), 400
    member_count = User.query.filter_by(clan_id=clan.id).count()
    if member_count >= clan.max_members:
        return jsonify({'success': False, 'error': 'В клане достигнут максимум участников'}), 400
    req = ClanJoinRequest.query.filter_by(id=request_id, clan_id=clan_id, status='pending').first()
    if not req:
        return jsonify({'success': False, 'error': 'Заявка не найдена'}), 404
    req.user.clan_id = clan_id
    # Новые участники клана по умолчанию — Вассал
    req.user.clan_rank = CLAN_RANK_VASSAL
    req.status = 'accepted'
    joiner_id = req.user_id
    from achievements import increment_counter, COUNTER_CLAN_JOINED
    increment_counter(joiner_id, COUNTER_CLAN_JOINED)
    newly_joiner = _check_achievements(joiner_id)
    db.session.commit()
    return jsonify({'success': True, 'newly_unlocked': newly_joiner})


@app.route('/api/clan/<int:clan_id>/reject/<int:request_id>', methods=['POST'])
@login_required
def api_clan_reject_request(clan_id, request_id):
    """Отклонить заявку (владелец, Герцог или Маркиз клана)"""
    clan = Clan.query.get_or_404(clan_id)
    user = current_user
    if not user.clan_id or user.clan_id != clan.id:
        return jsonify({'success': False, 'error': 'Вы не состоите в этом клане'}), 403
    if clan.owner_id != user.id and (user.clan_rank or CLAN_RANK_VASSAL) not in (CLAN_RANK_DUKE, CLAN_RANK_MARQUIS):
        return jsonify({'success': False, 'error': 'Недостаточно прав для отклонения заявок'}), 403
    req = ClanJoinRequest.query.filter_by(id=request_id, clan_id=clan_id, status='pending').first()
    if not req:
        return jsonify({'success': False, 'error': 'Заявка не найдена'}), 404
    req.status = 'rejected'
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/clan/<int:clan_id>/kick/<int:user_id>', methods=['POST'])
@login_required
def api_clan_kick(clan_id, user_id):
    """Исключить участника из клана (владелец или Герцог клана). На клан вешается штраф: 1 час без приёма новых участников."""
    clan = Clan.query.get_or_404(clan_id)
    user = current_user
    if not user.clan_id or user.clan_id != clan.id:
        return jsonify({'success': False, 'error': 'Вы не состоите в этом клане'}), 403
    if clan.owner_id != user.id and (user.clan_rank or CLAN_RANK_VASSAL) != CLAN_RANK_DUKE:
        return jsonify({'success': False, 'error': 'Недостаточно прав для исключения участников'}), 403
    target = User.query.get_or_404(user_id)
    if target.clan_id != clan_id:
        return jsonify({'success': False, 'error': 'Пользователь не в вашем клане'}), 400
    if target.id == clan.owner_id:
        return jsonify({'success': False, 'error': 'Нельзя исключить владельца'}), 400
    target.clan_id = None
    target.clan_rank = None
    clan.accept_ban_until = datetime.now() + timedelta(hours=CLAN_ACCEPT_BAN_HOURS)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/clan/<int:clan_id>/expand-slot', methods=['POST'])
@login_required
def api_clan_expand_slot(clan_id):
    """Купить дополнительное место в клане (только владелец). Стоимость — CLAN_EXTRA_SLOT_PRICE Нумов."""
    clan = Clan.query.get_or_404(clan_id)
    if current_user.clan_id != clan.id:
        return jsonify({'success': False, 'error': 'Вы не состоите в этом клане'}), 403
    if clan.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только владелец клана может расширить место'}), 403
    current_max = clan.max_members or CLAN_DEFAULT_MAX_MEMBERS
    if current_max >= CLAN_MAX_MEMBERS_LIMIT:
        return jsonify({
            'success': False,
            'error': f'Достигнут лимит: в клане не может быть больше {CLAN_MAX_MEMBERS_LIMIT} человек',
            'max_members': current_max,
        }), 400
    balance = current_user.nums_balance or 0
    if balance < CLAN_EXTRA_SLOT_PRICE:
        return jsonify({
            'success': False,
            'error': 'Недостаточно Нумов',
            'balance': balance,
            'price': CLAN_EXTRA_SLOT_PRICE,
        }), 400
    current_user.nums_balance = balance - CLAN_EXTRA_SLOT_PRICE
    clan.max_members = current_max + 1
    db.session.commit()
    return jsonify({
        'success': True,
        'max_members': clan.max_members,
        'balance': current_user.nums_balance,
    })


@app.route('/api/clan/<int:clan_id>/transfer-ownership', methods=['POST'])
@login_required
def api_clan_transfer_ownership(clan_id):
    """Передать владение кланом другому участнику (только текущий владелец)."""
    clan = Clan.query.get_or_404(clan_id)
    if clan.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только владелец может передать владение'}), 403
    data = request.get_json() or {}
    try:
        new_owner_id = int(data.get('user_id') or 0)
    except (TypeError, ValueError):
        new_owner_id = 0
    if not new_owner_id:
        return jsonify({'success': False, 'error': 'Укажите user_id нового владельца'}), 400
    if new_owner_id == current_user.id:
        return jsonify({'success': False, 'error': 'Вы уже владелец'}), 400
    new_owner = User.query.get(new_owner_id)
    if not new_owner or new_owner.clan_id != clan_id:
        return jsonify({'success': False, 'error': 'Пользователь не состоит в вашем клане'}), 400
    # Старый владелец теряет особый статус владения; если у него не было явного звания, назначим Вассала.
    old_owner = current_user
    if not old_owner.clan_rank:
        old_owner.clan_rank = CLAN_RANK_VASSAL
    # Новый владелец получает статус Великий князь, звание определяется логикой clan_title (без необходимости явно задавать clan_rank).
    clan.owner_id = new_owner_id
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/clan/<int:clan_id>/unlock-gif-flag', methods=['POST'])
@login_required
def api_clan_unlock_gif_flag(clan_id):
    """Покупка возможности загружать GIF-флаг клана (только владелец клана)."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    clan = Clan.query.get_or_404(clan_id)
    if current_user.clan_id != clan.id:
        return jsonify({'success': False, 'error': 'Вы не состоите в этом клане'}), 403
    if clan.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только владелец клана может купить эту возможность'}), 403
    if clan.can_use_gif_flag:
        return jsonify({'success': True, 'already_unlocked': True, 'can_use_gif_flag': True,
                        'balance': current_user.nums_balance or 0})
    balance = current_user.nums_balance or 0
    if balance < CLAN_GIF_FLAG_PRICE:
        return jsonify({
            'success': False,
            'error': 'Недостаточно Нумов',
            'balance': balance,
            'price': CLAN_GIF_FLAG_PRICE,
        }), 400
    current_user.nums_balance = balance - CLAN_GIF_FLAG_PRICE
    clan.can_use_gif_flag = True
    db.session.commit()
    return jsonify({
        'success': True,
        'can_use_gif_flag': True,
        'balance': current_user.nums_balance,
    })


@app.route('/api/clan/<int:clan_id>/rename', methods=['POST'])
@login_required
def api_clan_rename(clan_id):
    """Платное изменение названия клана (только создатель клана)."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}), 403
    clan = Clan.query.get_or_404(clan_id)
    if current_user.clan_id != clan.id:
        return jsonify({'success': False, 'error': 'Вы не состоите в этом клане'}), 403
    if clan.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только создатель клана может менять название'}, ), 403
    data = request.get_json() or {}
    new_name = (data.get('name') or '').strip()
    if not new_name or len(new_name) < 2:
        return jsonify({'success': False, 'error': 'Название клана должно быть не менее 2 символов'}), 400
    if len(new_name) > MAX_CLAN_NAME_LENGTH:
        return jsonify({'success': False, 'error': f'Название клана не должно превышать {MAX_CLAN_NAME_LENGTH} символов'}), 400
    existing = Clan.query.filter(Clan.name == new_name, Clan.id != clan.id).first()
    if existing:
        return jsonify({'success': False, 'error': 'Клан с таким названием уже существует'}), 400
    balance = current_user.nums_balance or 0
    if balance < CLAN_RENAME_PRICE:
        return jsonify({
            'success': False,
            'error': 'Недостаточно Нумов',
            'balance': balance,
            'price': CLAN_RENAME_PRICE,
        }), 400
    current_user.nums_balance = balance - CLAN_RENAME_PRICE
    clan.name = new_name
    db.session.commit()
    return jsonify({
        'success': True,
        'clan_name': clan.name,
        'balance': current_user.nums_balance,
    })


@app.route('/api/clan/<int:clan_id>/rank/<int:user_id>', methods=['POST'])
@login_required
def api_clan_set_rank(clan_id, user_id):
    """Изменить звание участника клана (только создатель клана)."""
    clan = Clan.query.get_or_404(clan_id)
    if clan.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только создатель клана может изменять звания'}), 403
    target = User.query.get_or_404(user_id)
    if target.clan_id != clan_id:
        return jsonify({'success': False, 'error': 'Пользователь не состоит в этом клане'}), 400
    if target.id == clan.owner_id:
        return jsonify({'success': False, 'error': 'Нельзя изменить звание владельца клана'}), 400
    data = request.get_json() or {}
    rank = (data.get('rank') or '').strip()
    allowed_ranks = {
        CLAN_RANK_VASSAL,
        CLAN_RANK_KNIGHT,
        CLAN_RANK_BARON,
        CLAN_RANK_COUNT,
        CLAN_RANK_MARQUIS,
        CLAN_RANK_DUKE,
    }
    if rank not in allowed_ranks:
        return jsonify({'success': False, 'error': 'Некорректное звание'}), 400
    target.clan_rank = rank
    from achievements import set_counter_max, COUNTER_CLAN_RANK_TIER, CLAN_RANK_TIERS
    tier = CLAN_RANK_TIERS.get(rank, 0)
    set_counter_max(target.id, COUNTER_CLAN_RANK_TIER, tier)
    newly = _check_achievements(target.id)
    db.session.commit()
    return jsonify({'success': True, 'title': target.clan_title, 'newly_unlocked': newly})


@app.route('/api/clan/chat/unread-count')
@login_required
def api_clan_chat_unread_count():
    """Количество новых сообщений от других участников (id > after_id). Параметр: after_id (опционально)."""
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Вы не в клане'}), 400
    after_id = request.args.get('after_id', type=int) or 0
    count = ClanChatMessage.query.filter(
        ClanChatMessage.clan_id == current_user.clan_id,
        ClanChatMessage.id > after_id,
        ClanChatMessage.user_id != current_user.id,
    ).count()
    return jsonify({'success': True, 'count': count})


@app.route('/api/clan/chat', methods=['GET'])
@login_required
def api_clan_chat_list():
    """Список сообщений чата клана (только для участников клана).
    Параметры: limit (по умолчанию 20), before_id (подгрузить старые), after_id (только новые, для опроса).
    """
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Вы не в клане'}), 400
    limit = min(int(request.args.get('limit', 20)), 100)
    before_id = request.args.get('before_id', type=int)
    after_id = request.args.get('after_id', type=int)
    base = ClanChatMessage.query.filter_by(clan_id=current_user.clan_id)

    if after_id:
        # Только новые сообщения (для опроса)
        messages = base.filter(ClanChatMessage.id > after_id).order_by(ClanChatMessage.id.asc()).all()
        items = [
            {'id': m.id, 'user_id': m.user_id, 'author_name': m.user.character_name or m.user.username,
             'text': filter_chat_text(m.text), 'created_at': m.created_at.isoformat() if m.created_at else None}
            for m in messages
        ]
        return jsonify({'success': True, 'messages': items})
    if before_id:
        # Подгрузка старых сообщений
        messages = base.filter(ClanChatMessage.id < before_id).order_by(
            ClanChatMessage.id.desc()
        ).limit(limit + 1).all()
        has_more = len(messages) > limit
        messages = list(reversed(messages[:limit]))
        items = [
            {'id': m.id, 'user_id': m.user_id, 'author_name': m.user.character_name or m.user.username,
             'text': filter_chat_text(m.text), 'created_at': m.created_at.isoformat() if m.created_at else None}
            for m in messages
        ]
        return jsonify({'success': True, 'messages': items, 'has_more': has_more})
    # Первая загрузка: последние limit сообщений
    total = base.count()
    messages = base.order_by(ClanChatMessage.id.desc()).limit(limit).all()
    messages = list(reversed(messages))
    items = [
        {'id': m.id, 'user_id': m.user_id, 'author_name': m.user.character_name or m.user.username,
         'text': filter_chat_text(m.text), 'created_at': m.created_at.isoformat() if m.created_at else None}
        for m in messages
    ]
    return jsonify({'success': True, 'messages': items, 'has_more': total > limit})


@app.route('/api/clan/chat', methods=['POST'])
@login_required
def api_clan_chat_send():
    """Отправить сообщение в чат клана."""
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Вы не в клане'}), 400
    data = request.get_json() or request.form
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'success': False, 'error': 'Текст сообщения не может быть пустым'}), 400
    if len(text) > 2000:
        return jsonify({'success': False, 'error': 'Сообщение слишком длинное'}), 400
    text = filter_chat_text(text)
    msg = ClanChatMessage(clan_id=current_user.clan_id, user_id=current_user.id, text=text)
    db.session.add(msg)
    from achievements import increment_counter, COUNTER_CLAN_CHAT
    increment_counter(current_user.id, COUNTER_CLAN_CHAT)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': {
            'id': msg.id,
            'user_id': msg.user_id,
            'author_name': current_user.character_name or current_user.username,
            'text': msg.text,
            'created_at': msg.created_at.isoformat() if msg.created_at else None,
        },
        'newly_unlocked': newly,
    })


# Чат с администратором (битва за территорию)
TERRITORY_ADMIN_CHAT_TEXT_MAX = 200
TERRITORY_ADMIN_CHAT_PAGE_SIZE = 20


def _admin_chat_message_to_item(m):
    return {
        'id': m.id,
        'author_name': m.author_name or 'Администратор',
        'text': filter_chat_text(m.text),
        'is_from_admin': m.is_from_admin,
        'created_at': m.created_at.isoformat() if m.created_at else None,
    }


@app.route('/api/territory/admin-chat/send', methods=['POST'])
def api_territory_admin_chat_send():
    """Отправить сообщение администратору. Доступно и гостям. Тело: author_name, text (макс. 200 символов), guest_key (опционально, для гостя)."""
    data = request.get_json() or request.form
    if current_user.is_authenticated:
        author_name = (data.get('author_name') or '').strip() or (current_user.character_name or current_user.username)
        user_id = current_user.id
        guest_key = None
    else:
        author_name = (data.get('author_name') or '').strip()
        if not author_name:
            author_name = 'Гость'
        user_id = None
        guest_key = (data.get('guest_key') or '').strip() or None
        if not guest_key:
            guest_key = str(uuid.uuid4())
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'success': False, 'error': 'Текст сообщения не может быть пустым'}), 400
    if len(text) > TERRITORY_ADMIN_CHAT_TEXT_MAX:
        return jsonify({'success': False, 'error': 'Сообщение не более {} символов'.format(TERRITORY_ADMIN_CHAT_TEXT_MAX)}), 400
    if len(author_name) > 200:
        author_name = author_name[:200]
    text = filter_chat_text(text)
    msg = TerritoryAdminChatMessage(
        user_id=user_id,
        guest_key=guest_key,
        author_name=author_name,
        text=text,
        is_from_admin=False,
    )
    db.session.add(msg)
    db.session.commit()
    out = {'success': True, 'message': _admin_chat_message_to_item(msg)}
    if guest_key and not current_user.is_authenticated:
        out['guest_key'] = guest_key
    return jsonify(out)


@app.route('/api/territory/admin-chat/messages')
def api_territory_admin_chat_messages():
    """Список сообщений чата. Для авторизованных — по user_id, для гостей — guest_key в query. Пагинация: limit (макс. 50), before_id (подгрузка старых). По умолчанию последние 20."""
    limit = min(int(request.args.get('limit', TERRITORY_ADMIN_CHAT_PAGE_SIZE)), 50)
    before_id = request.args.get('before_id', type=int)
    guest_key = (request.args.get('guest_key') or '').strip() or None
    if current_user.is_authenticated:
        base = TerritoryAdminChatMessage.query.filter_by(user_id=current_user.id)
    elif guest_key:
        base = TerritoryAdminChatMessage.query.filter_by(guest_key=guest_key)
    else:
        return jsonify({'success': False, 'error': 'Укажите guest_key или войдите'}), 400
    total = base.count()
    if before_id:
        messages = base.filter(TerritoryAdminChatMessage.id < before_id).order_by(
            TerritoryAdminChatMessage.id.desc()
        ).limit(limit + 1).all()
        has_more = len(messages) > limit
        messages = list(reversed(messages[:limit]))
    else:
        messages = base.order_by(TerritoryAdminChatMessage.id.desc()).limit(limit).all()
        messages = list(reversed(messages))
        has_more = total > limit
    items = [_admin_chat_message_to_item(m) for m in messages]
    return jsonify({'success': True, 'messages': items, 'has_more': has_more})


@app.route('/api/territory/admin-chat/unread-count')
def api_territory_admin_chat_unread_count():
    """Количество непрочитанных (ответы админа с id > after_id). Параметр after_id. Для гостя — guest_key."""
    after_id = request.args.get('after_id', type=int) or 0
    guest_key = (request.args.get('guest_key') or '').strip() or None
    if current_user.is_authenticated:
        q = TerritoryAdminChatMessage.query.filter(
            TerritoryAdminChatMessage.user_id == current_user.id,
            TerritoryAdminChatMessage.is_from_admin == True,
            TerritoryAdminChatMessage.id > after_id,
        )
    elif guest_key:
        q = TerritoryAdminChatMessage.query.filter(
            TerritoryAdminChatMessage.guest_key == guest_key,
            TerritoryAdminChatMessage.is_from_admin == True,
            TerritoryAdminChatMessage.id > after_id,
        )
    else:
        return jsonify({'success': True, 'count': 0})
    count = q.count()
    return jsonify({'success': True, 'count': count})


# Главная — карта битвы (как раньше)
@app.route('/')
def index():
    return redirect(url_for('territory_battle_page'))

# Страница игры для класса
@app.route('/class/<int:class_id>')
@admin_required
def class_game(class_id):
    class_obj = db.get_or_404(Class, class_id)
    valera_prizes = Prize.query.filter_by(prize_type='valera').all()
    students_prizes = Prize.query.filter_by(prize_type='students').all()
    shop_items = ShopItem.query.filter_by(shop_context=SHOP_CONTEXT_GAME).order_by(ShopItem.price).all()
    return render_template('game.html',
                         class_obj=class_obj,
                         valera_prizes=[p.to_dict() for p in valera_prizes],
                         students_prizes=[p.to_dict() for p in students_prizes],
                         shop_items=shop_items)

# API для получения баланса
@app.route('/api/class/<int:class_id>/balance')
def get_balance(class_id):
    class_obj = db.get_or_404(Class, class_id)
    return jsonify({
        'students_balance': class_obj.students_balance,
        'valera_balance': class_obj.valera_balance
    })

# API для применения изменения баланса (дельт)
@app.route('/api/class/<int:class_id>/balance/delta', methods=['POST'])
def apply_balance_delta(class_id):
    """
    Атомарно применяет изменения (дельты) к балансу учащихся и Валеры.
    В отличие от /balance (POST), который принимает абсолютные значения,
    этот эндпоинт добавляет изменения на стороне сервера.
    """
    class_obj = db.get_or_404(Class, class_id)
    data = request.get_json(silent=True) or {}

    try:
        students_delta = int(data.get('students_delta', 0) or 0)
        valera_delta = int(data.get('valera_delta', 0) or 0)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректные значения дельт'}), 400

    class_obj.students_balance = (class_obj.students_balance or 0) + students_delta
    class_obj.valera_balance = (class_obj.valera_balance or 0) + valera_delta
    db.session.commit()

    return jsonify({
        'success': True,
        'students_balance': class_obj.students_balance,
        'valera_balance': class_obj.valera_balance
    })

# API для обновления баланса
@app.route('/api/class/<int:class_id>/balance', methods=['POST'])
def update_balance(class_id):
    class_obj = db.get_or_404(Class, class_id)
    data = request.json
    if 'students_balance' in data:
        class_obj.students_balance = data['students_balance']
    if 'valera_balance' in data:
        class_obj.valera_balance = data['valera_balance']
    db.session.commit()
    return jsonify({'success': True})

# Админка: бывшая стартовая страница — рейтинг классов
@app.route('/admin/')
@admin_required
def admin_index():
    ratio = case(
        (Class.valera_balance == 0, case(
            (Class.students_balance > 0, 999999.0),
            else_=0.0
        )),
        else_=cast(Class.students_balance, Float) / cast(Class.valera_balance, Float)
    )
    classes = Class.query.order_by(ratio.desc()).all()
    return render_template('rating.html', classes=classes, registration_enabled=get_territory_registration_enabled())

# Панель администратора - классы
@app.route('/admin/classes')
@admin_required
def admin_classes():
    classes = Class.query.all()
    return render_template('admin/classes.html', classes=classes)

# API для управления классами
@app.route('/api/classes', methods=['POST'])
@admin_required
def create_class():
    data = request.json
    if Class.query.filter_by(name=data['name']).first():
        return jsonify({'success': False, 'error': 'Класс с таким названием уже существует'}), 400
    
    new_class = Class(
        name=data['name'],
        students_balance=0,
        valera_balance=0
    )
    db.session.add(new_class)
    db.session.commit()
    return jsonify({'success': True, 'class': new_class.to_dict()})

@app.route('/api/classes/<int:class_id>', methods=['PUT'])
@admin_required
def update_class(class_id):
    class_obj = db.get_or_404(Class, class_id)
    data = request.json
    
    if 'name' in data:
        if Class.query.filter_by(name=data['name']).first() and Class.query.filter_by(name=data['name']).first().id != class_id:
            return jsonify({'success': False, 'error': 'Класс с таким названием уже существует'}), 400
        class_obj.name = data['name']
    if 'students_balance' in data:
        class_obj.students_balance = data['students_balance']
    if 'valera_balance' in data:
        class_obj.valera_balance = data['valera_balance']
    
    db.session.commit()
    return jsonify({'success': True, 'class': class_obj.to_dict()})

@app.route('/api/classes/<int:class_id>', methods=['DELETE'])
@admin_required
def delete_class(class_id):
    class_obj = db.get_or_404(Class, class_id)
    db.session.delete(class_obj)
    db.session.commit()
    return jsonify({'success': True})

# API для управления учащимися
@app.route('/api/classes/<int:class_id>/students', methods=['GET'])
@admin_required
def get_students(class_id):
    class_obj = db.get_or_404(Class, class_id)
    students = Student.query.filter_by(class_id=class_id).all()
    
    students_payload = []
    for s in students:
        payload = s.to_dict()
        payload['selection_count'] = StudentSelection.query.filter_by(
            student_id=s.id,
            class_id=class_id
        ).count()
        students_payload.append(payload)
    
    return jsonify({'success': True, 'students': students_payload})

@app.route('/api/classes/<int:class_id>/students', methods=['POST'])
@admin_required
def add_students(class_id):
    class_obj = db.get_or_404(Class, class_id)
    data = request.json
    
    if 'names' not in data or not data['names']:
        return jsonify({'success': False, 'error': 'Не указаны имена учащихся'}), 400
    
    # Разбиваем строку имен через запятую
    names_list = [name.strip() for name in data['names'].split(',') if name.strip()]
    
    if not names_list:
        return jsonify({'success': False, 'error': 'Не указаны имена учащихся'}), 400
    
    added_students = []
    for name in names_list:
        # Проверяем, не существует ли уже учащийся с таким именем в этом классе
        existing = Student.query.filter_by(class_id=class_id, name=name).first()
        if not existing:
            student = Student(name=name, class_id=class_id)
            db.session.add(student)
            added_students.append(student)
    
    db.session.commit()
    return jsonify({'success': True, 'students': [s.to_dict() for s in added_students]})

@app.route('/api/students/<int:student_id>', methods=['PUT'])
@admin_required
def update_student(student_id):
    student = db.get_or_404(Student, student_id)
    data = request.json
    
    if 'name' in data:
        # Проверяем, не существует ли уже учащийся с таким именем в этом классе
        existing = Student.query.filter_by(class_id=student.class_id, name=data['name']).first()
        if existing and existing.id != student_id:
            return jsonify({'success': False, 'error': 'Учащийся с таким именем уже существует в этом классе'}), 400
        student.name = data['name']
    
    db.session.commit()
    return jsonify({'success': True, 'student': student.to_dict()})

@app.route('/api/students/<int:student_id>', methods=['DELETE'])
@admin_required
def delete_student(student_id):
    student = db.get_or_404(Student, student_id)
    db.session.delete(student)
    db.session.commit()
    return jsonify({'success': True})

# API для случайного выбора учащегося
@app.route('/api/class/<int:class_id>/students/random', methods=['GET'])
@admin_required
def get_students_for_random(class_id):
    class_obj = db.get_or_404(Class, class_id)
    students = Student.query.filter_by(class_id=class_id).all()
    
    if not students:
        return jsonify({'success': False, 'error': 'В классе нет учащихся'}), 400
    
    # Подсчитываем количество выборов для каждого учащегося
    selection_counts = {}
    for student in students:
        count = StudentSelection.query.filter_by(student_id=student.id, class_id=class_id).count()
        selection_counts[student.id] = count
    
    # Находим минимальное количество выборов
    min_count = min(selection_counts.values()) if selection_counts else 0
    
    # Вычисляем веса: чем меньше выборов, тем больше вес
    # Вес = (min_count + 1) / (count + 1)
    student_weights = []
    for student in students:
        count = selection_counts[student.id]
        weight = (min_count + 1) / (count + 1)
        student_weights.append({
            'student': student.to_dict(),
            'weight': weight,
            'selection_count': count
        })
    
    return jsonify({'success': True, 'students': student_weights})

@app.route('/api/class/<int:class_id>/students/<int:student_id>/select', methods=['POST'])
@admin_required
def confirm_student_selection(class_id, student_id):
    class_obj = db.get_or_404(Class, class_id)
    student = db.get_or_404(Student, student_id)
    
    # Проверяем, что учащийся принадлежит классу
    if student.class_id != class_id:
        return jsonify({'success': False, 'error': 'Учащийся не принадлежит этому классу'}), 400
    
    # Сохраняем выбор
    selection = StudentSelection(student_id=student_id, class_id=class_id)
    db.session.add(selection)
    db.session.commit()
    
    return jsonify({'success': True, 'selection': selection.to_dict()})

@app.route('/api/class/<int:class_id>/students/<int:student_id>/rate', methods=['POST'])
@admin_required
def rate_student(class_id, student_id):
    db.get_or_404(Class, class_id)
    student = db.get_or_404(Student, student_id)
    
    # Проверяем, что учащийся принадлежит классу
    if student.class_id != class_id:
        return jsonify({'success': False, 'error': 'Учащийся не принадлежит этому классу'}), 400
    
    data = request.get_json(silent=True) or {}
    delta = data.get('delta', None)
    
    try:
        delta_int = int(delta)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректная оценка'}), 400
    
    if delta_int not in (-1, 0, 1):
        return jsonify({'success': False, 'error': 'Оценка должна быть -1, 0 или 1'}), 400
    
    student.rating = (student.rating or 0) + delta_int
    db.session.commit()
    
    return jsonify({'success': True, 'student': student.to_dict()})


@app.route('/api/class/<int:class_id>/students/<int:student_id>/redeem-rating', methods=['POST'])
@admin_required
def redeem_student_rating(class_id, student_id):
    db.get_or_404(Class, class_id)
    student = db.get_or_404(Student, student_id)
    
    # Проверяем, что учащийся принадлежит классу
    if student.class_id != class_id:
        return jsonify({'success': False, 'error': 'Учащийся не принадлежит этому классу'}), 400
    
    data = request.get_json(silent=True) or {}
    action = data.get('action', None)
    rating = student.rating or 0
    
    # reward_9: >=5, списать 5
    # reward_10: >=10, списать 10
    # (оставляем совместимость со старым reward_8 -> reward_9, reward_9 -> reward_10)
    if action in ('reward_9', 'reward_8'):
        if rating < 5:
            return jsonify({'success': False, 'error': 'Недостаточно рейтинга для получения 9 баллов'}), 400
        student.rating = rating - 5
    elif action in ('reward_10', 'reward_9_old'):
        if rating < 10:
            return jsonify({'success': False, 'error': 'Недостаточно рейтинга для получения 10 баллов'}), 400
        student.rating = rating - 10
    elif action == 'redeem_2':
        if rating > -3:
            return jsonify({'success': False, 'error': 'Это действие доступно только при рейтинге -3 или ниже'}), 400
        student.rating = rating + 3
    else:
        return jsonify({'success': False, 'error': 'Некорректное действие'}), 400
    
    db.session.commit()
    return jsonify({'success': True, 'student': student.to_dict()})

# Панель администратора - призы
@app.route('/admin/prizes')
@admin_required
def admin_prizes():
    valera_prizes = Prize.query.filter_by(prize_type='valera').all()
    students_prizes = Prize.query.filter_by(prize_type='students').all()
    shop_items = ShopItem.query.filter_by(shop_context=SHOP_CONTEXT_GAME).order_by(ShopItem.price).all()
    return render_template('admin/prizes.html',
                         valera_prizes=valera_prizes,
                         students_prizes=students_prizes,
                         shop_items=shop_items)

# API для управления призами
@app.route('/api/prizes', methods=['POST'])
@admin_required
def create_prize():
    data = request.json
    new_prize = Prize(
        name=data['name'],
        prize_type=data['prize_type'],
        students_change=data.get('students_change', 0),
        valera_change=data.get('valera_change', 0),
        probability=data.get('probability', 'medium')
    )
    db.session.add(new_prize)
    db.session.commit()
    return jsonify({'success': True, 'prize': new_prize.to_dict()})

@app.route('/api/prizes/<int:prize_id>', methods=['PUT'])
@admin_required
def update_prize(prize_id):
    prize = db.get_or_404(Prize, prize_id)
    data = request.json
    
    if 'name' in data:
        prize.name = data['name']
    if 'prize_type' in data:
        prize.prize_type = data['prize_type']
    if 'students_change' in data:
        prize.students_change = data['students_change']
    if 'valera_change' in data:
        prize.valera_change = data['valera_change']
    if 'probability' in data:
        prize.probability = data['probability']
    
    db.session.commit()
    return jsonify({'success': True, 'prize': prize.to_dict()})

@app.route('/api/prizes/<int:prize_id>', methods=['DELETE'])
@admin_required
def delete_prize(prize_id):
    prize = db.get_or_404(Prize, prize_id)
    db.session.delete(prize)
    db.session.commit()
    return jsonify({'success': True})

# API для управления призами магазина
@app.route('/api/shop-items', methods=['POST'])
@admin_required
def create_shop_item():
    """Создать товар лавки призов (game). Используется в admin/prizes."""
    data = request.json
    new_item = ShopItem(
        name=data.get('name', '').strip() or 'Товар',
        price=int(data.get('price', 0)),
        category=data.get('category', 'game'),
        shop_context=SHOP_CONTEXT_GAME
    )
    db.session.add(new_item)
    db.session.commit()
    return jsonify({'success': True, 'item': new_item.to_dict()})

@app.route('/api/shop-items/<int:item_id>', methods=['PUT'])
@admin_required
def update_shop_item(item_id):
    item = db.get_or_404(ShopItem, item_id)
    if item.shop_context != SHOP_CONTEXT_GAME:
        return jsonify({'success': False, 'error': 'Товар не найден'}), 404
    data = request.json
    
    if 'name' in data:
        item.name = data['name']
    if 'price' in data:
        item.price = data['price']
    
    db.session.commit()
    return jsonify({'success': True, 'item': item.to_dict()})

@app.route('/api/shop-items/<int:item_id>', methods=['DELETE'])
@admin_required
def delete_shop_item(item_id):
    item = db.get_or_404(ShopItem, item_id)
    if item.shop_context != SHOP_CONTEXT_GAME:
        return jsonify({'success': False, 'error': 'Товар не найден'}), 404
    db.session.delete(item)
    db.session.commit()
    return jsonify({'success': True})

# Страница задачи недели
@app.route('/weekly-task')
def weekly_task():
    # Получаем таблицу лидеров (первые решившие для всех задач) с пагинацией
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # Получаем все задачи, которые были решены
    all_tasks = WeeklyTask.query.all()
    leaders_list = []
    for task in all_tasks:
        first_solver = TaskSolution.query.filter_by(
            task_id=task.id,
            is_correct=True
        ).order_by(TaskSolution.solved_at.asc()).first()
        if first_solver:
            leaders_list.append({
                'task_title': task.title,
                'user_name': first_solver.user_name,
                'solved_at': first_solver.solved_at
            })
    
    # Сортируем по дате решения (от новых к старым)
    leaders_list.sort(key=lambda x: x['solved_at'], reverse=True)
    
    # Создаем пагинацию вручную
    total = len(leaders_list)
    start = (page - 1) * per_page
    end = start + per_page
    leaders_page = leaders_list[start:end]
    
    # Создаем объект пагинации
    class Pagination:
        def __init__(self, page, per_page, total):
            self.page = page
            self.per_page = per_page
            self.total = total
            self.pages = (total + per_page - 1) // per_page if total > 0 else 1
            self.has_prev = page > 1
            self.has_next = page < self.pages
            self.prev_num = page - 1 if self.has_prev else None
            self.next_num = page + 1 if self.has_next else None
    
    leaders_paginated = Pagination(page, per_page, total)
    leaders_paginated.items = leaders_page
    
    active_task = WeeklyTask.query.filter_by(is_active=True).first()
    if not active_task:
        return render_template('weekly_task.html', task=None, first_solver=None, leaders_paginated=leaders_paginated, is_task_solved=False, next_update_time=None, next_update_timestamp=None)
    
    # Получаем первое правильное решение
    first_solution = TaskSolution.query.filter_by(
        task_id=active_task.id,
        is_correct=True
    ).order_by(TaskSolution.solved_at.asc()).first()
    
    is_task_solved = first_solution is not None
    
    # Вычисляем следующее воскресенье в 09:00 на основе времени последнего обновления задачи
    next_update_time = None
    next_update_timestamp = None
    
    # Определяем базовое время для вычисления
    if active_task.last_updated:
        task_update_time = active_task.last_updated
        if task_update_time.tzinfo:
            task_update_time = task_update_time.replace(tzinfo=None)
    else:
        # Если last_updated не установлено, используем created_at или текущее время
        task_update_time = active_task.created_at if active_task.created_at else datetime.now()
        if task_update_time.tzinfo:
            task_update_time = task_update_time.replace(tzinfo=None)
    
    # Вычисляем следующее воскресенье в 09:00 от времени обновления задачи
    # Воскресенье = 6 (0 = понедельник, 6 = воскресенье)
    days_until_sunday = (6 - task_update_time.weekday()) % 7
    
    if days_until_sunday == 0:
        # Если обновление было в воскресенье, проверяем время
        target_time = task_update_time.replace(hour=9, minute=0, second=0, microsecond=0)
        if task_update_time >= target_time:
            # Если обновление было в 09:00 или после, берем следующее воскресенье
            days_until_sunday = 7
    
    next_sunday = task_update_time.replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=days_until_sunday)
    
    # Проверяем, не в прошлом ли это время. Если да, вычисляем следующее воскресенье от текущего времени
    now = datetime.now()
    if next_sunday < now:
        # Если следующее воскресенье уже прошло, вычисляем следующее от текущего времени
        next_sunday = get_next_sunday_9am()
    
    # Передаем и строку для отладки, и timestamp для JavaScript
    next_update_time = next_sunday.isoformat()
    next_update_timestamp = int(next_sunday.timestamp() * 1000)  # В миллисекундах для JavaScript
    
    return render_template('weekly_task.html', 
                         task=active_task, 
                         first_solver=first_solution,
                         leaders_paginated=leaders_paginated,
                         is_task_solved=is_task_solved,
                         next_update_time=next_update_time,
                         next_update_timestamp=next_update_timestamp)

# API для отправки ответа на задачу
@app.route('/api/weekly-task/submit', methods=['POST'])
def submit_task_answer():
    data = request.json
    user_name = data.get('user_name', '').strip()
    answer = data.get('answer', '').strip()
    
    if not user_name or not answer:
        return jsonify({'success': False, 'error': 'Имя и ответ обязательны'}), 400
    
    active_task = WeeklyTask.query.filter_by(is_active=True).first()
    if not active_task:
        return jsonify({'success': False, 'error': 'Нет активной задачи'}), 404
    
    # Проверяем, не решена ли уже задача
    existing_solution = TaskSolution.query.filter_by(
        task_id=active_task.id,
        is_correct=True
    ).first()
    
    if existing_solution:
        return jsonify({'success': False, 'error': 'Задача уже решена'}), 400
    
    # Проверяем правильность ответа (без учета регистра и пробелов)
    is_correct = active_task.correct_answer.strip().lower() == answer.strip().lower()
    
    # Сохраняем решение
    solution = TaskSolution(
        task_id=active_task.id,
        user_name=user_name,
        answer=answer,
        is_correct=is_correct,
        solved_at=now_utc_plus_3()
    )
    db.session.add(solution)
    db.session.commit()
    
    if is_correct:
        return jsonify({
            'success': True,
            'correct': True,
            'user_name': user_name,
            'answer': active_task.correct_answer
        })
    else:
        return jsonify({
            'success': True,
            'correct': False,
            'message': 'Неверный ответ. Попробуйте еще раз!'
        })

# Панель администратора - задачи
@app.route('/admin/tasks')
@admin_required
def admin_tasks():
    page = request.args.get('page', 1, type=int)
    per_page = 10
    tasks = WeeklyTask.query.order_by(WeeklyTask.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Проверяем для каждой задачи, решена ли она правильно
    tasks_solved = {}
    for task in tasks.items:
        has_solution = TaskSolution.query.filter_by(
            task_id=task.id,
            is_correct=True
        ).first() is not None
        tasks_solved[task.id] = has_solution
    
    return render_template('admin/tasks.html', tasks=tasks, tasks_solved=tasks_solved)


@app.route('/admin/change-password', methods=['POST'])
@admin_required
def admin_change_password():
    current_password = (request.form.get('current_password') or '').strip()
    new_password = request.form.get('new_password') or ''
    new_password_confirm = request.form.get('new_password_confirm') or ''

    def _safe_back_redirect():
        ref = request.referrer or ''
        try:
            if ref and request.host_url and ref.startswith(request.host_url):
                return redirect(ref)
        except Exception:
            pass
        return redirect(url_for('admin_tasks'))

    # Базовая валидация
    if not current_password or not new_password or not new_password_confirm:
        flash('Заполните все поля для смены пароля.', 'error')
        return _safe_back_redirect()

    if not current_user.check_password(current_password):
        flash('Текущий пароль указан неверно.', 'error')
        return _safe_back_redirect()

    if new_password != new_password_confirm:
        flash('Новый пароль и повтор не совпадают.', 'error')
        return _safe_back_redirect()

    if len(new_password) < 6:
        flash('Новый пароль должен быть не короче 6 символов.', 'error')
        return _safe_back_redirect()

    current_user.set_password(new_password)
    db.session.commit()
    flash('Пароль администратора успешно изменён.', 'info')
    return _safe_back_redirect()


@app.route('/change-password', methods=['POST'])
@login_required
def user_change_password():
    current_password = (request.form.get('current_password') or '').strip()
    new_password = request.form.get('new_password') or ''
    new_password_confirm = request.form.get('new_password_confirm') or ''

    def _safe_back_redirect():
        ref = request.referrer or ''
        try:
            if ref and request.host_url and ref.startswith(request.host_url):
                return redirect(ref)
        except Exception:
            pass
        return redirect(url_for('cabinet'))

    if not current_password or not new_password or not new_password_confirm:
        flash('Заполните все поля для смены пароля.', 'error')
        return _safe_back_redirect()

    if not current_user.check_password(current_password):
        flash('Текущий пароль указан неверно.', 'error')
        return _safe_back_redirect()

    if new_password != new_password_confirm:
        flash('Новый пароль и повтор не совпадают.', 'error')
        return _safe_back_redirect()

    if len(new_password) < 6:
        flash('Новый пароль должен быть не короче 6 символов.', 'error')
        return _safe_back_redirect()

    current_user.set_password(new_password)
    db.session.commit()
    flash('Пароль успешно изменён.', 'info')
    return _safe_back_redirect()

# API для получения списка задач (с пагинацией)
@app.route('/api/tasks')
@admin_required
def get_tasks():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    tasks = WeeklyTask.query.order_by(WeeklyTask.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify({
        'tasks': [task.to_dict() for task in tasks.items],
        'total': tasks.total,
        'pages': tasks.pages,
        'current_page': tasks.page,
        'has_next': tasks.has_next,
        'has_prev': tasks.has_prev
    })

# API для создания задачи
@app.route('/api/tasks', methods=['POST'])
@admin_required
def create_task():
    try:
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip() or None
        correct_answer = request.form.get('correct_answer', '').strip()
        is_active = request.form.get('is_active', 'false').lower() == 'true'
        
        if not title or not correct_answer:
            return jsonify({'success': False, 'error': 'Название и правильный ответ обязательны'}), 400
        
        # Если задача должна быть активной, деактивируем все остальные
        if is_active:
            WeeklyTask.query.update({WeeklyTask.is_active: False})
        
        # Обработка загрузки изображения
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Добавляем timestamp для уникальности
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                image_filename = filename
        
        new_task = WeeklyTask(
            title=title,
            description=description,
            image_filename=image_filename,
            correct_answer=correct_answer,
            is_active=is_active
        )
        db.session.add(new_task)
        db.session.commit()
        
        return jsonify({'success': True, 'task': new_task.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# API для обновления задачи
@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
@admin_required
def update_task(task_id):
    try:
        task = db.get_or_404(WeeklyTask, task_id)
        
        # Получаем данные из form-data или JSON
        if request.is_json:
            data = request.json
            title = data.get('title', '').strip()
            description = data.get('description', '').strip() or None
            correct_answer = data.get('correct_answer', '').strip()
            is_active = data.get('is_active', False)
            delete_image = data.get('delete_image', False)
        else:
            title = request.form.get('title', '').strip()
            description = request.form.get('description', '').strip() or None
            correct_answer = request.form.get('correct_answer', '').strip()
            is_active = request.form.get('is_active', 'false').lower() == 'true'
            delete_image = request.form.get('delete_image', 'false').lower() == 'true'
        
        if title:
            task.title = title
        if description is not None:
            task.description = description
        if correct_answer:
            task.correct_answer = correct_answer
        
        # Обработка изображения
        if delete_image and task.image_filename:
            # Удаляем старое изображение
            old_filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
            if os.path.exists(old_filepath):
                os.remove(old_filepath)
            task.image_filename = None
        
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                # Удаляем старое изображение, если есть
                if task.image_filename:
                    old_filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
                    if os.path.exists(old_filepath):
                        os.remove(old_filepath)
                
                # Сохраняем новое изображение
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                task.image_filename = filename
        
        # Обработка активности задачи
        if is_active != task.is_active:
            if is_active:
                # Деактивируем все остальные задачи
                WeeklyTask.query.filter(WeeklyTask.id != task_id).update({WeeklyTask.is_active: False})
            task.is_active = is_active
        
        db.session.commit()
        return jsonify({'success': True, 'task': task.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# API для удаления задачи
@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
@admin_required
def delete_task(task_id):
    task = db.get_or_404(WeeklyTask, task_id)
    
    # Удаляем изображение, если есть
    if task.image_filename:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
        if os.path.exists(filepath):
            os.remove(filepath)
    
    db.session.delete(task)
    db.session.commit()
    return jsonify({'success': True})

# API для переключения активности задачи
@app.route('/api/tasks/<int:task_id>/toggle-active', methods=['POST'])
@admin_required
def toggle_task_active(task_id):
    task = db.get_or_404(WeeklyTask, task_id)
    
    if task.is_active:
        task.is_active = False
    else:
        # Деактивируем все остальные задачи
        WeeklyTask.query.filter(WeeklyTask.id != task_id).update({WeeklyTask.is_active: False})
        task.is_active = True
    
    db.session.commit()
    return jsonify({'success': True, 'task': task.to_dict()})

# Маршрут для получения изображений задач
@app.route('/uploads/tasks/<filename>')
def uploaded_task_image(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# API для получения времени до следующего обновления задачи
@app.route('/api/weekly-task/next-update')
def get_next_update_time():
    """Возвращает время до следующего обновления задачи недели"""
    next_sunday = get_next_sunday_9am()
    now = datetime.now()
    time_until = next_sunday - now
    
    return jsonify({
        'next_update': next_sunday.isoformat(),
        'seconds_until': int(time_until.total_seconds()),
        'days': time_until.days,
        'hours': time_until.seconds // 3600,
        'minutes': (time_until.seconds % 3600) // 60
    })

# ==================== РЕЙД БОССА ====================

# Панель администратора - рейд босса
@app.route('/admin/boss-raid')
@admin_required
def admin_boss_raid():
    bosses = Boss.query.all()
    return render_template('admin/boss_raid.html', bosses=bosses)


# Панель администратора - настройки битвы за территорию
@app.route('/admin/territory-battle')
@admin_required
def admin_territory_battle():
    regions = TerritoryRegionConfig.query.order_by(TerritoryRegionConfig.region_index).all()
    clans = Clan.query.order_by(Clan.name).all()
    generators = TaskGenerator.query.order_by(TaskGenerator.name).all()
    registration_enabled = get_territory_registration_enabled()
    capture_enabled, capture_start_time, capture_end_time = get_territory_capture_settings()
    capture_start_time_iso = capture_start_time.strftime('%Y-%m-%dT%H:%M') if capture_start_time else ''
    capture_end_time_iso = capture_end_time.strftime('%Y-%m-%dT%H:%M') if capture_end_time else ''
    shop_items = ShopItem.query.filter_by(shop_context=SHOP_CONTEXT_TERRITORY).order_by(ShopItem.category, ShopItem.sort_order, ShopItem.id).all()
    game_updates = GameUpdate.query.order_by(GameUpdate.created_at.desc()).limit(100).all()
    return render_template('admin/territory_battle.html', regions=regions, clans=clans, generators=generators, registration_enabled=registration_enabled, capture_enabled=capture_enabled, capture_start_time_iso=capture_start_time_iso, capture_end_time_iso=capture_end_time_iso, shop_items=shop_items, game_updates=game_updates)


@app.route('/admin/territory-battle/generators', methods=['POST'])
@admin_required
def admin_territory_generator_create():
    """Создать генератор заданий (только название)."""
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'error': 'Укажите название генератора'}), 400
    g = TaskGenerator(name=name)
    db.session.add(g)
    db.session.commit()
    return jsonify({'success': True, 'id': g.id, 'name': g.name})


@app.route('/admin/territory-battle/settings', methods=['POST'])
@admin_required
def admin_territory_settings():
    """Включить/отключить регистрацию участников, захват областей и время старта."""
    data = request.get_json() or {}
    enabled = data.get('registration_enabled')
    if enabled is None:
        return jsonify({'success': False, 'error': 'registration_enabled required'}), 400
    s = TerritoryBattleSetting.query.first()
    if not s:
        s = TerritoryBattleSetting(registration_enabled=bool(enabled))
        db.session.add(s)
    else:
        s.registration_enabled = bool(enabled)
    if 'capture_enabled' in data:
        s.capture_enabled = bool(data['capture_enabled'])
    if 'capture_start_time' in data:
        val = data['capture_start_time']
        if val is None or (isinstance(val, str) and not val.strip()):
            s.capture_start_time = None
        else:
            try:
                from datetime import datetime
                st = datetime.fromisoformat(str(val).strip().replace('Z', '+00:00'))
                s.capture_start_time = st.replace(tzinfo=None) if st.tzinfo else st
            except (ValueError, TypeError):
                s.capture_start_time = None
    if 'capture_end_time' in data:
        val = data['capture_end_time']
        if val is None or (isinstance(val, str) and not val.strip()):
            s.capture_end_time = None
        else:
            try:
                from datetime import datetime
                et = datetime.fromisoformat(str(val).strip().replace('Z', '+00:00'))
                s.capture_end_time = et.replace(tzinfo=None) if et.tzinfo else et
            except (ValueError, TypeError):
                s.capture_end_time = None
    db.session.commit()
    _invalidate_territory_settings_cache()
    return jsonify({
        'success': True,
        'registration_enabled': s.registration_enabled,
        'capture_enabled': s.capture_enabled,
        'capture_start_time': s.capture_start_time.isoformat() if s.capture_start_time else None,
        'capture_end_time': s.capture_end_time.isoformat() if s.capture_end_time else None
    })


@app.route('/admin/territory-battle/region/<int:region_index>', methods=['POST'])
@admin_required
def admin_territory_region_save(region_index):
    data = request.get_json() or {}
    cfg = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
    if not cfg:
        cfg = TerritoryRegionConfig(region_index=region_index, display_name=data.get('display_name', ''), is_locked=False)
        db.session.add(cfg)
    cfg.display_name = data.get('display_name', cfg.display_name)
    if 'description' in data:
        cfg.description = (data.get('description') or '').strip() or None
    cfg.is_locked = bool(data.get('is_locked', cfg.is_locked))
    if 'task_generator_id' in data:
        gen_id = data.get('task_generator_id')
        cfg.task_generator_id = int(gen_id) if gen_id else None
    db.session.commit()
    return jsonify({'success': True})


@app.route('/admin/territory-battle/updates', methods=['POST'])
@admin_required
def admin_territory_updates_create():
    """Добавить запись об обновлении игры."""
    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    content = (data.get('content') or '').strip()
    show_on_main = bool(data.get('show_on_main'))
    if not title:
        return jsonify({'success': False, 'error': 'Укажите заголовок'}), 400
    u = GameUpdate(title=title, content=content, show_on_main=show_on_main)
    db.session.add(u)
    db.session.commit()
    return jsonify({'success': True, 'id': u.id, 'title': u.title, 'content': u.content, 'created_at': u.created_at.isoformat() if u.created_at else None})


@app.route('/admin/territory-battle/updates/<int:update_id>', methods=['GET', 'POST'])
@admin_required
def admin_territory_updates_get_or_update(update_id):
    """GET: получить запись. POST: редактировать запись."""
    u = GameUpdate.query.get_or_404(update_id)
    if request.method == 'GET':
        return jsonify({
            'id': u.id,
            'title': u.title,
            'content': u.content or '',
            'show_on_main': bool(u.show_on_main),
            'created_at': u.created_at.isoformat() if u.created_at else None,
        })
    data = request.get_json() or {}
    if 'title' in data:
        title = (data.get('title') or '').strip()
        if not title:
            return jsonify({'success': False, 'error': 'Заголовок не может быть пустым'}), 400
        u.title = title
    if 'content' in data:
        u.content = (data.get('content') or '').strip()
    if 'show_on_main' in data:
        u.show_on_main = bool(data.get('show_on_main'))
    db.session.commit()
    return jsonify({'success': True})


@app.route('/admin/territory-battle/updates/<int:update_id>/delete', methods=['POST'])
@admin_required
def admin_territory_updates_delete(update_id):
    """Удалить запись об обновлении."""
    u = GameUpdate.query.get_or_404(update_id)
    db.session.delete(u)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/admin/territory-battle/class/<int:class_id>', methods=['POST'])
@admin_required
def admin_territory_class_save(class_id):
    class_obj = db.get_or_404(Class, class_id)
    if request.content_type and 'multipart/form-data' in request.content_type:
        class_obj.territory_fill_color = request.form.get('territory_fill_color') or class_obj.territory_fill_color
        f = request.files.get('territory_heraldry')
        if f and f.filename and secure_filename(f.filename):
            ext = os.path.splitext(f.filename)[1].lower()
            if ext in {'.png', '.jpg', '.jpeg', '.gif', '.webp'}:
                filename = f'class_{class_id}_{secure_filename(f.filename)}'
                folder = os.path.join(app.root_path, 'static', 'uploads', 'territory_heraldry')
                os.makedirs(folder, exist_ok=True)
                path = os.path.join(folder, filename)
                f.save(path)
                class_obj.territory_heraldry_filename = f'uploads/territory_heraldry/{filename}'
    else:
        data = request.get_json() or {}
        class_obj.territory_fill_color = data.get('territory_fill_color') if data.get('territory_fill_color') is not None else class_obj.territory_fill_color
    db.session.commit()
    return jsonify({'success': True, 'territory_fill_color': class_obj.territory_fill_color, 'territory_heraldry_filename': class_obj.territory_heraldry_filename})


@app.route('/admin/territory-battle/clan/<int:clan_id>/members', methods=['GET'])
@admin_required
def admin_territory_clan_members(clan_id):
    """Возвращает список участников клана."""
    clan = db.get_or_404(Clan, clan_id)
    members = User.query.filter_by(clan_id=clan_id).order_by(User.character_name, User.username).all()
    data = [{
        'id': u.id,
        'username': u.username,
        'character_name': u.character_name or u.username,
        'is_owner': u.id == clan.owner_id
    } for u in members]
    return jsonify({'success': True, 'clan_name': clan.name, 'members': data})


@app.route('/admin/territory-battle/clan/<int:clan_id>/delete', methods=['POST'])
@admin_required
def admin_territory_clan_delete(clan_id):
    """Удаляет клан: исключает участников, сбрасывает владение областями и связанными сущностями, удаляет клан."""
    clan = db.get_or_404(Clan, clan_id)
    # Исключить всех участников
    User.query.filter_by(clan_id=clan_id).update({'clan_id': None})
    # Сбросить владение областями
    TerritoryRegionState.query.filter_by(owner_clan_id=clan_id).update(
        {'owner_clan_id': None, 'strength': 0}
    )
    # Удалить заявки на вступление
    ClanJoinRequest.query.filter_by(clan_id=clan_id).delete()
    # Удалить объявления о найме
    ClanRecruitmentAd.query.filter_by(clan_id=clan_id).delete()
    # Удалить сообщения чата клана
    ClanChatMessage.query.filter_by(clan_id=clan_id).delete()
    # Удалить метку клана на карте
    ClanTerritoryMarker.query.filter_by(clan_id=clan_id).delete()
    # Сбросить клановые бафы
    ActiveItemBuff.query.filter_by(clan_id=clan_id).delete()
    db.session.delete(clan)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/admin/territory-battle/clan/<int:clan_id>', methods=['POST'])
@admin_required
def admin_territory_clan_save(clan_id):
    clan = db.get_or_404(Clan, clan_id)
    if request.content_type and 'multipart/form-data' in request.content_type:
        name = (request.form.get('clan_name') or '').strip()
        if name:
            existing = Clan.query.filter(Clan.name == name, Clan.id != clan_id).first()
            if existing:
                return jsonify({'success': False, 'error': 'Клан с таким названием уже существует'}), 400
            if len(name) > MAX_CLAN_NAME_LENGTH:
                return jsonify({'success': False, 'error': f'Название клана не должно превышать {MAX_CLAN_NAME_LENGTH} символов'}), 400
            clan.name = name
        clan.color = request.form.get('territory_fill_color') or clan.color
        f = request.files.get('territory_heraldry')
        if f and f.filename and secure_filename(f.filename):
            ext = os.path.splitext(f.filename)[1].lower()
            base_ext = ext.lstrip('.')
            allowed = False
            if base_ext in CLAN_FLAG_BASE_EXTENSIONS:
                allowed = True
            elif base_ext == 'gif' and clan.can_use_gif_flag:
                allowed = True
            if allowed:
                folder = os.path.join(app.root_path, app.config['CLAN_FLAG_FOLDER'])
                filename = f'clan_{clan_id}_{secure_filename(f.filename)}'
                path = os.path.join(folder, filename)
                f.save(path)
                clan.flag_filename = f'uploads/clan_flags/{filename}'
    else:
        data = request.get_json() or {}
        if data.get('territory_fill_color') is not None:
            clan.color = data.get('territory_fill_color')
        name = (data.get('clan_name') or '').strip()
        if name:
            existing = Clan.query.filter(Clan.name == name, Clan.id != clan_id).first()
            if existing:
                return jsonify({'success': False, 'error': 'Клан с таким названием уже существует'}), 400
            if len(name) > MAX_CLAN_NAME_LENGTH:
                return jsonify({'success': False, 'error': f'Название клана не должно превышать {MAX_CLAN_NAME_LENGTH} символов'}), 400
            clan.name = name
    db.session.commit()
    return jsonify({'success': True, 'territory_fill_color': clan.color, 'territory_heraldry_filename': clan.flag_filename, 'clan_name': clan.name})


TERRITORY_DEFAULT_NAMES = [
    'Jihočeský', 'Jihomoravský', 'Karlovarský', 'Královéhradecký', 'Liberecký',
    'Moravskoslezský', 'Olomoucký', 'Pardubický', 'Zlínský', 'Plzeňský',
    'Prague', 'Středočeský', 'Ústecký', 'Vysočina'
]


@app.route('/admin/territory-battle/reset', methods=['POST'])
@admin_required
def admin_territory_reset():
    """Сброс битвы за территорию: карта и сооружения, все кланы, участники без клана; не-админы — как после регистрации (уровень 1, навыки, древо умений, нумы, только стартовый набор лавки территории). Админы: только сброс клана/карты/статистики территории, прогресс и инвентарь не трогаются. Очищаются дуэли и вызовы PvP, присутствие и чат арены. Требуется пароль администратора."""
    data = request.get_json() or {}
    password = (data.get('password') or '').strip()
    if not password:
        return jsonify({'success': False, 'error': 'Введите пароль администратора'}), 400
    if not current_user.check_password(password):
        return jsonify({'success': False, 'error': 'Неверный пароль'}), 403

    non_admin_users = User.query.filter_by(is_admin=False).all()
    non_admin_ids = [u.id for u in non_admin_users]

    for i in range(28):
        st = TerritoryRegionState.query.filter_by(region_index=i).first()
        if st:
            st.owner_class_id = None
            st.owner_clan_id = None
            st.strength = 0
        else:
            db.session.add(TerritoryRegionState(region_index=i, owner_class_id=None, owner_clan_id=None, strength=0))
    for stats in UserTerritoryStats.query.all():
        stats.total_damage_dealt = 0
        stats.total_influence_points = 0

    TerritoryRegionStructure.query.delete(synchronize_session=False)
    DemogorgonDamage.query.delete(synchronize_session=False)
    DemogorgonArmy.query.delete(synchronize_session=False)
    ClanTerritoryMarker.query.delete(synchronize_session=False)
    ActiveItemBuff.query.delete(synchronize_session=False)
    ClanChatMessage.query.delete(synchronize_session=False)
    ClanJoinRequest.query.delete(synchronize_session=False)
    ClanRecruitmentAd.query.delete(synchronize_session=False)

    User.query.update({User.clan_id: None, User.clan_rank: None}, synchronize_session=False)
    Clan.query.delete(synchronize_session=False)

    # PvP арена и дуэли (история побед/поражений и активные бои)
    PvPDuel.query.delete(synchronize_session=False)
    PvPDuelChallenge.query.delete(synchronize_session=False)
    PvPArenaChatMessage.query.delete(synchronize_session=False)
    PvPArenaPresence.query.delete(synchronize_session=False)

    if non_admin_ids:
        pur_rows = (
            db.session.query(UserShopPurchase.id)
            .join(ShopItem, UserShopPurchase.shop_item_id == ShopItem.id)
            .filter(
                UserShopPurchase.user_id.in_(non_admin_ids),
                ShopItem.shop_context == SHOP_CONTEXT_TERRITORY,
            )
            .all()
        )
        pur_ids = [r[0] for r in pur_rows]
        if pur_ids:
            UserEquipment.query.filter(UserEquipment.purchase_id.in_(pur_ids)).delete(synchronize_session=False)
            UserShopPurchase.query.filter(UserShopPurchase.id.in_(pur_ids)).delete(synchronize_session=False)

        UserAbility.query.filter(UserAbility.user_id.in_(non_admin_ids)).delete(synchronize_session=False)
        User.query.filter_by(is_admin=False).update(
            {
                User.level: 1,
                User.experience: 0,
                User.damage_skill: 0,
                User.defense_skill: 0,
                User.energy_skill: 0,
                User.ability_class: None,
                User.current_energy: None,
                User.energy_last_refill_at: None,
                User.nums_balance: 0,
                User.clan_join_ban_until: None,
            },
            synchronize_session=False,
        )
        for u in non_admin_users:
            grant_default_territory_shop_items(u)

    db.session.commit()
    return jsonify({'success': True})


# --- Админ: чаты с пользователями (битва за территорию) ---
@app.route('/api/admin/territory-battle/admin-chat/threads')
@admin_required
def api_admin_territory_admin_chat_threads():
    """Список тредов: и по user_id, и по guest_key (гости)."""
    out = []
    # Треды авторизованных пользователей
    subq = db.session.query(
        TerritoryAdminChatMessage.user_id,
        db.func.max(TerritoryAdminChatMessage.created_at).label('last_at'),
    ).filter(TerritoryAdminChatMessage.user_id.isnot(None)).group_by(TerritoryAdminChatMessage.user_id).subquery()
    user_threads = db.session.query(User.id, User.username, User.character_name, subq.c.last_at).join(
        subq, User.id == subq.c.user_id
    ).order_by(subq.c.last_at.desc()).all()
    for user_id, username, character_name, last_at in user_threads:
        last_msg = TerritoryAdminChatMessage.query.filter_by(user_id=user_id).order_by(
            TerritoryAdminChatMessage.created_at.desc()
        ).first()
        preview = (last_msg.text[:50] + '…') if last_msg and len(last_msg.text) > 50 else (last_msg.text if last_msg else '')
        out.append({
            'user_id': user_id,
            'guest_key': None,
            'display_name': character_name or username,
            'username': username,
            'last_at': last_at.isoformat() if last_at else None,
            'last_preview': preview,
        })
    # Треды гостей
    guest_subq = db.session.query(
        TerritoryAdminChatMessage.guest_key,
        db.func.max(TerritoryAdminChatMessage.created_at).label('last_at'),
    ).filter(TerritoryAdminChatMessage.guest_key.isnot(None)).group_by(TerritoryAdminChatMessage.guest_key).subquery()
    guest_keys = db.session.query(TerritoryAdminChatMessage.guest_key).distinct().filter(
        TerritoryAdminChatMessage.guest_key.isnot(None)
    ).all()
    for (gk,) in guest_keys:
        last_msg = TerritoryAdminChatMessage.query.filter_by(guest_key=gk).order_by(
            TerritoryAdminChatMessage.created_at.desc()
        ).first()
        last_at = last_msg.created_at if last_msg else None
        preview = (last_msg.text[:50] + '…') if last_msg and len(last_msg.text) > 50 else (last_msg.text if last_msg else '')
        first_user_msg = TerritoryAdminChatMessage.query.filter_by(guest_key=gk, is_from_admin=False).order_by(
            TerritoryAdminChatMessage.id.asc()
        ).first()
        guest_name = first_user_msg.author_name if first_user_msg else 'Гость'
        out.append({
            'user_id': None,
            'guest_key': gk,
            'display_name': guest_name,
            'username': 'guest',
            'last_at': last_at.isoformat() if last_at else None,
            'last_preview': preview,
        })
    out.sort(key=lambda x: (x['last_at'] or ''), reverse=True)
    return jsonify({'success': True, 'threads': out})


def _admin_thread_messages_query(user_id=None, guest_key=None):
    if user_id is not None:
        return TerritoryAdminChatMessage.query.filter_by(user_id=user_id)
    if guest_key:
        return TerritoryAdminChatMessage.query.filter_by(guest_key=guest_key)
    return None


@app.route('/api/admin/territory-battle/admin-chat/thread/<int:user_id>/messages')
@admin_required
def api_admin_territory_admin_chat_thread_messages(user_id):
    """Сообщения в треде с пользователем user_id."""
    q = _admin_thread_messages_query(user_id=user_id)
    if not q: return jsonify({'success': False, 'error': 'Not found'}), 404
    messages = q.order_by(TerritoryAdminChatMessage.created_at.asc()).all()
    items = []
    for m in messages:
        author = 'Администратор' if m.is_from_admin else (m.author_name or 'Пользователь')
        items.append({
            'id': m.id,
            'author_name': author,
            'text': m.text,
            'is_from_admin': m.is_from_admin,
            'created_at': m.created_at.isoformat() if m.created_at else None,
        })
    return jsonify({'success': True, 'messages': items})


@app.route('/api/admin/territory-battle/admin-chat/thread/guest/<guest_key>/messages')
@admin_required
def api_admin_territory_admin_chat_thread_guest_messages(guest_key):
    """Сообщения в треде гостя."""
    q = _admin_thread_messages_query(guest_key=guest_key)
    if not q: return jsonify({'success': False, 'error': 'Not found'}), 404
    messages = q.order_by(TerritoryAdminChatMessage.created_at.asc()).all()
    items = []
    for m in messages:
        author = 'Администратор' if m.is_from_admin else (m.author_name or 'Гость')
        items.append({
            'id': m.id,
            'author_name': author,
            'text': m.text,
            'is_from_admin': m.is_from_admin,
            'created_at': m.created_at.isoformat() if m.created_at else None,
        })
    return jsonify({'success': True, 'messages': items})


@app.route('/api/admin/territory-battle/admin-chat/thread/<int:user_id>/reply', methods=['POST'])
@admin_required
def api_admin_territory_admin_chat_reply(user_id):
    """Ответ администратора пользователю. Тело: text (макс. 200 символов)."""
    User.query.get_or_404(user_id)
    data = request.get_json() or request.form
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'success': False, 'error': 'Текст ответа не может быть пустым'}), 400
    if len(text) > TERRITORY_ADMIN_CHAT_TEXT_MAX:
        return jsonify({'success': False, 'error': 'Ответ не более {} символов'.format(TERRITORY_ADMIN_CHAT_TEXT_MAX)}), 400
    text = filter_chat_text(text)
    msg = TerritoryAdminChatMessage(user_id=user_id, guest_key=None, author_name=None, text=text, is_from_admin=True)
    db.session.add(msg)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': {
            'id': msg.id,
            'author_name': 'Администратор',
            'text': msg.text,
            'is_from_admin': True,
            'created_at': msg.created_at.isoformat() if msg.created_at else None,
        }
    })


@app.route('/api/admin/territory-battle/admin-chat/thread/guest/<guest_key>/reply', methods=['POST'])
@admin_required
def api_admin_territory_admin_chat_reply_guest(guest_key):
    """Ответ администратора гостю."""
    data = request.get_json() or request.form
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'success': False, 'error': 'Текст ответа не может быть пустым'}), 400
    if len(text) > TERRITORY_ADMIN_CHAT_TEXT_MAX:
        return jsonify({'success': False, 'error': 'Ответ не более {} символов'.format(TERRITORY_ADMIN_CHAT_TEXT_MAX)}), 400
    if not TerritoryAdminChatMessage.query.filter_by(guest_key=guest_key).first():
        return jsonify({'success': False, 'error': 'Тред не найден'}), 404
    text = filter_chat_text(text)
    msg = TerritoryAdminChatMessage(user_id=None, guest_key=guest_key, author_name=None, text=text, is_from_admin=True)
    db.session.add(msg)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': {
            'id': msg.id,
            'author_name': 'Администратор',
            'text': msg.text,
            'is_from_admin': True,
            'created_at': msg.created_at.isoformat() if msg.created_at else None,
        }
    })


# --- Админ: редактор лавки (в разделе битвы за территорию) ---
@app.route('/api/admin/shop/items')
@admin_required
def api_admin_shop_items():
    """Список товаров лавки битвы за территорию для админки."""
    items = ShopItem.query.filter_by(shop_context=SHOP_CONTEXT_TERRITORY).order_by(ShopItem.category, ShopItem.sort_order, ShopItem.id).all()
    out = []
    for item in items:
        d = _shop_item_to_dict(item, include_effects=True)
        out.append(d)
    return jsonify({'success': True, 'items': out})


def _shop_save_image(file, item_id=None):
    """Сохранить загруженное изображение товара; вернуть путь относительно static (uploads/shop/...)."""
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else 'jpg'
    if ext not in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
        return None
    folder = os.path.join(app.root_path, app.config['SHOP_IMAGE_FOLDER'])
    os.makedirs(folder, exist_ok=True)
    prefix = 'item_' + (str(item_id) if item_id else 'new')
    filename = f'{prefix}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.{ext}'
    filepath = os.path.join(folder, filename)
    file.save(filepath)
    return f'uploads/shop/{filename}'


@app.route('/api/admin/shop/item', methods=['POST'])
@admin_required
def api_admin_shop_item_create():
    """Создать товар лавки. Form: name, description, price, category, image; effects = JSON array."""
    name = (request.form.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'error': 'Укажите название'}), 400
    try:
        price = int(request.form.get('price', 0))
    except (TypeError, ValueError):
        price = 0
    category = (request.form.get('category') or '').strip().lower()
    if category not in (
        SHOP_CATEGORY_ENHANCEMENT,
        SHOP_CATEGORY_CURSE,
        SHOP_CATEGORY_EQUIPMENT,
        SHOP_CATEGORY_SPECIAL,
        SHOP_CATEGORY_CHEST,
    ):
        category = SHOP_CATEGORY_ENHANCEMENT
    description = (request.form.get('description') or '').strip() or None
    effects_json = request.form.get('effects', '[]')
    try:
        effects_list = json.loads(effects_json) if isinstance(effects_json, str) else (effects_json if isinstance(effects_json, list) else [])
    except Exception:
        effects_list = []
    equipment_slot = (request.form.get('equipment_slot') or '').strip().lower() or None
    grade = (request.form.get('grade') or '').strip().lower() or None
    if grade not in ('d', 'c', 'b', 'a', 's'):
        grade = None
    special_type = (request.form.get('special_type') or '').strip().lower() or None
    if category != SHOP_CATEGORY_SPECIAL:
        special_type = None
    chest_type = (request.form.get('chest_type') or CHEST_TYPE_NORMAL).strip().lower()
    if chest_type not in CHEST_TYPES:
        chest_type = CHEST_TYPE_NORMAL
    if category != SHOP_CATEGORY_CHEST:
        chest_type = None
    item = ShopItem(
        name=name,
        description=description,
        price=price,
        category=category,
        shop_context=SHOP_CONTEXT_TERRITORY,
        equipment_slot=equipment_slot if category == SHOP_CATEGORY_EQUIPMENT else None,
        grade=grade if category == SHOP_CATEGORY_EQUIPMENT else None,
        special_type=special_type,
        chest_type=chest_type,
    )
    db.session.add(item)
    db.session.flush()
    if 'image' in request.files:
        path = _shop_save_image(request.files['image'], item.id)
        if path:
            item.image_filename = path
    if 'chest_image_open' in request.files and request.files['chest_image_open'].filename:
        p2 = _shop_save_image(request.files['chest_image_open'], item.id)
        if p2:
            item.chest_image_open_filename = p2
    if category == SHOP_CATEGORY_CHEST:
        chest_rows = _parse_chest_drop_options_json(request.form.get('chest_drop_options', '[]'))
        _replace_shop_chest_drop_options(item.id, chest_rows)
        if not ShopChestDropOption.query.filter_by(shop_item_id=item.id).count():
            db.session.rollback()
            return jsonify({'success': False, 'error': 'Добавьте хотя бы один вариант дропа с наградой'}), 400
    else:
        _valid_targets = (SHOP_EFFECT_TARGET_SELF, SHOP_EFFECT_TARGET_CLAN, SHOP_EFFECT_TARGET_REGION)
        for e in effects_list:
            t = (e.get('target') or '').strip().lower()
            target = t if t in _valid_targets else SHOP_EFFECT_TARGET_SELF
            eff = ShopItemEffect(
                shop_item_id=item.id,
                effect_type=e.get('effect_type') or 'damage',
                percent_change=float(e.get('percent_change', 0)),
                target=target,
                duration_minutes=int(e['duration_minutes']) if e.get('duration_minutes') not in (None, '') else None,
            )
            db.session.add(eff)
    db.session.commit()
    item = db.session.get(ShopItem, item.id)
    return jsonify({'success': True, 'item': _shop_item_to_dict(item, include_effects=True)})


@app.route('/api/admin/shop/item/<int:item_id>', methods=['POST', 'PUT', 'DELETE'])
@admin_required
def api_admin_shop_item_update_delete(item_id):
    item = db.session.get(ShopItem, item_id)
    if not item or item.shop_context != SHOP_CONTEXT_TERRITORY:
        return jsonify({'success': False, 'error': 'Товар не найден'}), 404
    if request.method == 'DELETE':
        # После bulk-delete дропа у объекта item в сессии остаётся устаревшая коллекция
        # chest_drop_options — каскадное delete(item) даёт 500. Берём строку заново.
        _purge_shop_item_before_delete(item_id)
        db.session.flush()
        row = db.session.get(ShopItem, item_id)
        if row:
            db.session.delete(row)
        db.session.commit()
        return jsonify({'success': True})
    name = (request.form.get('name') or '').strip()
    if name:
        item.name = name
    description = request.form.get('description')
    if description is not None:
        item.description = description.strip() or None
    try:
        price = int(request.form.get('price', item.price))
        item.price = price
    except (TypeError, ValueError):
        pass
    category = (request.form.get('category') or '').strip().lower()
    if category in (
        SHOP_CATEGORY_ENHANCEMENT,
        SHOP_CATEGORY_CURSE,
        SHOP_CATEGORY_EQUIPMENT,
        SHOP_CATEGORY_SPECIAL,
        SHOP_CATEGORY_CHEST,
    ):
        item.category = category
    equipment_slot = request.form.get('equipment_slot')
    if equipment_slot is not None:
        equipment_slot = equipment_slot.strip().lower() or None
        item.equipment_slot = equipment_slot
    grade = request.form.get('grade')
    if grade is not None:
        grade = grade.strip().lower() or None
        if grade not in ('d', 'c', 'b', 'a', 's'):
            grade = None
        item.grade = grade
    # special_type задаётся только для категории special
    special_type = request.form.get('special_type')
    if special_type is not None:
        special_type = (special_type or '').strip().lower() or None
        if item.category == SHOP_CATEGORY_SPECIAL:
            item.special_type = special_type
        else:
            item.special_type = None

    chest_type_raw = request.form.get('chest_type')
    if chest_type_raw is not None:
        ct = (chest_type_raw or '').strip().lower()
        item.chest_type = ct if ct in CHEST_TYPES else CHEST_TYPE_NORMAL
    if item.category != SHOP_CATEGORY_CHEST:
        item.chest_type = None
        item.chest_image_open_filename = None
    if request.form.get('delete_chest_open_image') in ('1', 'true', 'yes'):
        item.chest_image_open_filename = None

    effects_json = request.form.get('effects', '[]')
    try:
        effects_list = json.loads(effects_json) if isinstance(effects_json, str) else (effects_json if isinstance(effects_json, list) else [])
    except Exception:
        effects_list = []
    if 'image' in request.files and request.files['image'].filename:
        path = _shop_save_image(request.files['image'], item.id)
        if path:
            item.image_filename = path
    if request.form.get('delete_image') in ('1', 'true', 'yes'):
        item.image_filename = None
    if 'chest_image_open' in request.files and request.files['chest_image_open'].filename:
        p_open = _shop_save_image(request.files['chest_image_open'], item.id)
        if p_open:
            item.chest_image_open_filename = p_open
    ShopItemEffect.query.filter_by(shop_item_id=item.id).delete()
    if item.category == SHOP_CATEGORY_CHEST:
        item.equipment_slot = None
        item.grade = None
        item.special_type = None
        chest_rows = _parse_chest_drop_options_json(request.form.get('chest_drop_options', '[]'))
        _replace_shop_chest_drop_options(item.id, chest_rows)
        if not ShopChestDropOption.query.filter_by(shop_item_id=item.id).count():
            db.session.rollback()
            return jsonify({'success': False, 'error': 'Добавьте хотя бы один вариант дропа с наградой'}), 400
    else:
        _detach_and_delete_shop_chest_drop_options(item.id)
        _valid_targets = (SHOP_EFFECT_TARGET_SELF, SHOP_EFFECT_TARGET_CLAN, SHOP_EFFECT_TARGET_REGION)
        for e in effects_list:
            t = (e.get('target') or '').strip().lower()
            target = t if t in _valid_targets else SHOP_EFFECT_TARGET_SELF
            eff = ShopItemEffect(
                shop_item_id=item.id,
                effect_type=e.get('effect_type') or 'damage',
                percent_change=float(e.get('percent_change', 0)),
                target=target,
                duration_minutes=int(e['duration_minutes']) if e.get('duration_minutes') not in (None, '') else None,
            )
            db.session.add(eff)
    db.session.commit()
    item = db.session.get(ShopItem, item_id)
    return jsonify({'success': True, 'item': _shop_item_to_dict(item, include_effects=True)})


def _resolve_primary_db_path() -> str | None:
    """
    Возвращает путь к основному SQLite-файлу приложения (valera.db).
    Пытаемся аккуратно поддержать разные варианты размещения (instance/ и cwd).
    """
    # На практике для Flask-SQLAlchemy sqlite:///valera.db обычно кладёт файл в instance/.
    try:
        engine_db = getattr(db.engine.url, "database", None)
    except Exception:
        engine_db = None

    candidates: list[str] = []
    if engine_db:
        candidates.append(engine_db)
        if not os.path.isabs(engine_db):
            candidates.append(os.path.join(app.instance_path, engine_db))
            candidates.append(os.path.join(current_path, engine_db))

    # Явный хинт: стандартный файл в instance/valera.db
    candidates.append(os.path.join(app.instance_path, "valera.db"))
    candidates.append(os.path.join(current_path, "valera.db"))

    for path in candidates:
        try:
            if path and os.path.exists(path) and os.path.isfile(path):
                return os.path.abspath(path)
        except Exception:
            continue
    return None


@app.route('/admin/download-db', methods=['GET'])
@admin_required
def admin_download_db():
    """
    Скачивание файла БД (только для админа).
    Отдаём копию файла, чтобы не упираться в блокировки/частичную запись.
    """
    db_path = _resolve_primary_db_path()
    if not db_path:
        return jsonify({'success': False, 'error': 'Файл базы данных не найден'}), 404

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f"valera_{timestamp}.db"

    tmp_dir = tempfile.gettempdir()
    tmp_path = os.path.join(tmp_dir, download_name)
    try:
        shutil.copy2(db_path, tmp_path)
    except Exception as e:
        logger.error(f"Не удалось создать копию БД для скачивания: {e}")
        return jsonify({'success': False, 'error': 'Не удалось подготовить файл для скачивания'}), 500

    @after_this_request
    def _cleanup(response):
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        return response

    return send_file(tmp_path, as_attachment=True, download_name=download_name)

# API для создания босса
@app.route('/api/bosses', methods=['POST'])
@admin_required
def create_boss():
    data = request.json
    name = data.get('name', '').strip()
    rewards_list = data.get('rewards_list', '').strip() or None
    
    if not name:
        return jsonify({'success': False, 'error': 'Имя босса обязательно'}), 400
    
    new_boss = Boss(
        name=name,
        rewards_list=rewards_list,
        is_active=False
    )
    db.session.add(new_boss)
    db.session.commit()
    return jsonify({'success': True, 'boss': new_boss.to_dict()})

# API для обновления босса
@app.route('/api/bosses/<int:boss_id>', methods=['PUT'])
@admin_required
def update_boss(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    data = request.json
    
    if 'name' in data:
        boss.name = data['name'].strip()
    if 'rewards_list' in data:
        boss.rewards_list = data['rewards_list'].strip() or None
    
    boss.updated_at = datetime.now()
    db.session.commit()
    return jsonify({'success': True, 'boss': boss.to_dict()})

# API для удаления босса
@app.route('/api/bosses/<int:boss_id>', methods=['DELETE'])
@admin_required
def delete_boss(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    
    # Удаляем изображения задач босса
    for task in boss.tasks:
        if task.image_filename:
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
            if os.path.exists(filepath):
                os.remove(filepath)
    
    db.session.delete(boss)
    db.session.commit()
    return jsonify({'success': True})

# API для переключения активности босса
@app.route('/api/bosses/<int:boss_id>/toggle-active', methods=['POST'])
@admin_required
def toggle_boss_active(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    
    if boss.is_active:
        boss.is_active = False
    else:
        # Деактивируем всех остальных боссов
        Boss.query.filter(Boss.id != boss_id).update({Boss.is_active: False})
        boss.is_active = True
    
    boss.updated_at = datetime.now()
    db.session.commit()
    return jsonify({'success': True, 'boss': boss.to_dict()})

# API для получения задач босса
@app.route('/api/bosses/<int:boss_id>/tasks')
@admin_required
def get_boss_tasks(boss_id):
    """
    Возвращает задачи босса постранично, чтобы не выгружать всё сразу.
    Query params:
      - page (1..)
      - per_page (1..100)
    """
    db.get_or_404(Boss, boss_id)

    try:
        page = int(request.args.get('page', 1))
    except Exception:
        page = 1
    try:
        per_page = int(request.args.get('per_page', 20))
    except Exception:
        per_page = 20

    if page < 1:
        page = 1
    if per_page < 1:
        per_page = 1
    if per_page > 100:
        per_page = 100

    pagination = (
        BossTask.query
        .filter_by(boss_id=boss_id)
        .order_by(BossTask.created_at.desc(), BossTask.id.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )

    return jsonify({
        'success': True,
        'tasks': [task.to_dict() for task in pagination.items],
        'page': page,
        'per_page': per_page,
        'total': pagination.total,
        'pages': pagination.pages
    })


# API для получения одной задачи босса (для редактирования без загрузки всех задач)
@app.route('/api/bosses/<int:boss_id>/tasks/<int:task_id>', methods=['GET'])
@admin_required
def get_boss_task(boss_id, task_id):
    db.get_or_404(Boss, boss_id)
    task = db.get_or_404(BossTask, task_id)
    if task.boss_id != boss_id:
        return jsonify({'success': False, 'error': 'Задача не принадлежит этому боссу'}), 400
    return jsonify({'success': True, 'task': task.to_dict()})

# API для получения количества задач босса (без загрузки самих задач)
@app.route('/api/bosses/<int:boss_id>/tasks/count')
@admin_required
def get_boss_tasks_count(boss_id):
    from sqlalchemy import func
    _ = db.get_or_404(Boss, boss_id)  # 404 если босса нет
    count = db.session.query(func.count(BossTask.id)).filter(BossTask.boss_id == boss_id).scalar() or 0
    return jsonify({'success': True, 'count': int(count)})

# API для создания задачи босса
@app.route('/api/bosses/<int:boss_id>/tasks', methods=['POST'])
@admin_required
def create_boss_task(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    
    try:
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip() or None
        correct_answer = request.form.get('correct_answer', '').strip()
        points = int(request.form.get('points', 0))
        
        if not title or not correct_answer:
            return jsonify({'success': False, 'error': 'Название и правильный ответ обязательны'}), 400
        
        if points < 0:
            return jsonify({'success': False, 'error': 'Стоимость в баллах не может быть отрицательной'}), 400
        
        # Обработка загрузки изображения
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"boss_{timestamp}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                image_filename = filename
        
        new_task = BossTask(
            boss_id=boss_id,
            title=title,
            description=description,
            image_filename=image_filename,
            correct_answer=correct_answer,
            points=points
        )
        db.session.add(new_task)
        db.session.commit()
        
        return jsonify({'success': True, 'task': new_task.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# API для обновления задачи босса
@app.route('/api/bosses/<int:boss_id>/tasks/<int:task_id>', methods=['PUT'])
@admin_required
def update_boss_task(boss_id, task_id):
    boss = db.get_or_404(Boss, boss_id)
    task = db.get_or_404(BossTask, task_id)
    
    if task.boss_id != boss_id:
        return jsonify({'success': False, 'error': 'Задача не принадлежит этому боссу'}), 400
    
    try:
        if request.is_json:
            data = request.json
            title = data.get('title', '').strip()
            description = data.get('description', '').strip() or None
            correct_answer = data.get('correct_answer', '').strip()
            points = data.get('points', task.points)
            delete_image = data.get('delete_image', False)
        else:
            title = request.form.get('title', '').strip()
            description = request.form.get('description', '').strip() or None
            correct_answer = request.form.get('correct_answer', '').strip()
            points = request.form.get('points', task.points)
            if isinstance(points, str):
                try:
                    points = int(points)
                except ValueError:
                    points = task.points
            delete_image = request.form.get('delete_image', 'false').lower() == 'true'
        
        if title:
            task.title = title
        if description is not None:
            task.description = description
        if correct_answer:
            task.correct_answer = correct_answer
        if points is not None and points >= 0:
            task.points = points
        
        # Обработка изображения
        if delete_image and task.image_filename:
            old_filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
            if os.path.exists(old_filepath):
                os.remove(old_filepath)
            task.image_filename = None
        
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                if task.image_filename:
                    old_filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
                    if os.path.exists(old_filepath):
                        os.remove(old_filepath)
                
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"boss_{timestamp}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                task.image_filename = filename
        
        db.session.commit()
        return jsonify({'success': True, 'task': task.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# API для удаления задачи босса
@app.route('/api/bosses/<int:boss_id>/tasks/<int:task_id>', methods=['DELETE'])
@admin_required
def delete_boss_task(boss_id, task_id):
    boss = db.get_or_404(Boss, boss_id)
    task = db.get_or_404(BossTask, task_id)
    
    if task.boss_id != boss_id:
        return jsonify({'success': False, 'error': 'Задача не принадлежит этому боссу'}), 400
    
    # Удаляем изображение, если есть
    if task.image_filename:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], task.image_filename)
        if os.path.exists(filepath):
            os.remove(filepath)
    
    db.session.delete(task)
    db.session.commit()
    return jsonify({'success': True})

# Страница рейд босса (доступна для всех)
@app.route('/raid-boss')
def raid_boss_page():
    # Получаем активного босса, если есть, иначе последнего созданного
    active_boss = Boss.query.filter_by(is_active=True).first()
    if not active_boss:
        # Если нет активного, берем последнего созданного босса
        active_boss = Boss.query.order_by(Boss.created_at.desc()).first()
    
    boss_animation_frames = list_animation_frame_urls('boss')

    if not active_boss:
        return render_template('raid_boss.html', boss=None, classes=[], boss_animation_frames=boss_animation_frames)
    
    # Получаем все классы для выбора
    classes = Class.query.all()
    
    # Вычисляем урон по классам
    class_damage = {}
    for class_obj in classes:
        damage = db.session.query(db.func.sum(BossTask.points)).join(
            BossTaskSolution, BossTaskSolution.task_id == BossTask.id
        ).filter(
            BossTaskSolution.boss_id == active_boss.id,
            BossTaskSolution.class_id == class_obj.id,
            BossTaskSolution.is_correct == True
        ).scalar() or 0
        class_damage[class_obj.id] = damage
    
    return render_template(
        'raid_boss.html',
        boss=active_boss,
        classes=classes,
        class_damage=class_damage,
        boss_animation_frames=boss_animation_frames
    )


# Страница записей об обновлениях игры (публичная, с пагинацией)
UPDATES_PER_PAGE = 10

@app.route('/updates')
def game_updates_page():
    page = request.args.get('page', 1, type=int)
    if page < 1:
        page = 1
    pagination = GameUpdate.query.order_by(GameUpdate.created_at.desc()).paginate(
        page=page, per_page=UPDATES_PER_PAGE, error_out=False
    )
    return render_template('game_updates.html', pagination=pagination)


# Битва за территорию
TERRITORY_MAX_STRENGTH = 5000
TERRITORY_STRENGTH_STEP_SAME = 25
TERRITORY_STRENGTH_STEP_OTHER = 25
GUEST_TERRITORY_SHOT_LIMIT = 5
GUEST_TERRITORY_SHOTS_SESSION_KEY = 'guest_territory_shots'
GUEST_TERRITORY_PENDING_TASK_SESSION_KEY = 'guest_territory_pending_task'
GUEST_TERRITORY_STRENGTH_SESSION_KEY = 'guest_territory_strength'


def _guest_territory_shots_used():
    try:
        return max(0, int(session.get(GUEST_TERRITORY_SHOTS_SESSION_KEY) or 0))
    except (TypeError, ValueError):
        return 0


def _guest_territory_shots_left():
    return max(0, GUEST_TERRITORY_SHOT_LIMIT - _guest_territory_shots_used())


def _guest_territory_trial_allowed():
    """Гость может сделать пробные выстрелы, если регистрация и захват включены."""
    if current_user.is_authenticated:
        return False
    if not get_territory_registration_enabled():
        return False
    capture_enabled, _, _ = get_territory_capture_settings()
    return bool(capture_enabled)


def _guest_territory_need_register_response():
    return jsonify({
        'success': False,
        'error': 'Пробные выстрелы закончились. Зарегистрируйтесь, чтобы продолжить битву.',
        'guest_need_register': True,
        'guest_shots_used': _guest_territory_shots_used(),
        'guest_shots_left': 0,
        'guest_shot_limit': GUEST_TERRITORY_SHOT_LIMIT,
    }), 403


def _guest_territory_strength_overlay():
    raw = session.get(GUEST_TERRITORY_STRENGTH_SESSION_KEY) or {}
    overlay = {}
    if not isinstance(raw, dict):
        return overlay
    for key, val in raw.items():
        try:
            overlay[int(key)] = max(0, int(val))
        except (TypeError, ValueError):
            continue
    return overlay


def _guest_territory_display_strength(region_index, real_strength):
    overlay = _guest_territory_strength_overlay()
    real = max(0, int(real_strength or 0))
    if region_index in overlay:
        return max(0, min(real, overlay[region_index]))
    return real


def _apply_guest_territory_strength_overlay(state_by_index):
    overlay = _guest_territory_strength_overlay()
    if not overlay:
        return
    for region_index, visual in overlay.items():
        if region_index in state_by_index:
            real = state_by_index[region_index].get('strength') or 0
            state_by_index[region_index]['strength'] = max(0, min(int(real), int(visual)))
        else:
            state_by_index[region_index] = {
                'owner_clan_id': None,
                'strength': max(0, int(visual)),
            }

@app.route('/territory-battle')
def territory_battle_page():
    # Администратор видит страницу как незарегистрированный пользователь (только просмотр, без участия)
    registration_enabled = get_territory_registration_enabled()
    capture_enabled, capture_start_time, capture_end_time = get_territory_capture_settings()
    is_admin = current_user.is_authenticated and getattr(current_user, 'is_admin', False)
    if is_admin:
        clan_id = None
        can_participate = False
        user_logged_in = False
    else:
        clan_id = current_user.clan_id if current_user.is_authenticated else None
        user_logged_in = current_user.is_authenticated
        can_participate = user_logged_in and registration_enabled and capture_enabled
    clans = Clan.query.order_by(Clan.name).all()
    clans_json = []
    for c in clans:
        clans_json.append({
            'id': c.id,
            'name': c.name,
            'territory_fill_color': c.color or '#6b7280',
            'territory_heraldry_url': url_for('static', filename=_avatar_static_filename(c.flag_filename)) if c.flag_filename else None
        })
    regions_config = TerritoryRegionConfig.query.order_by(TerritoryRegionConfig.region_index).all()
    regions_json = [{'region_index': r.region_index, 'display_name': r.display_name, 'description': r.description or '', 'is_locked': r.is_locked} for r in regions_config]
    states = TerritoryRegionState.query.order_by(TerritoryRegionState.region_index).all()
    state_by_index = {s.region_index: {'owner_clan_id': s.owner_clan_id, 'strength': s.strength} for s in states}
    # Начислить доход с сооружений лидеру клана при заходе на страницу только создателя клана (как восстановление энергии — за всё прошедшее время)
    if user_logged_in and not is_admin and clan_id and getattr(current_user, 'clan_obj', None) and current_user.clan_obj.owner_id == current_user.id:
        process_territory_structure_payouts(clan_id)
    structures_by_region = {s.region_index: {'structure_type': s.structure_type, 'last_payout_at': s.last_payout_at} for s in TerritoryRegionStructure.query.all()}
    for ri, data in structures_by_region.items():
        if ri in state_by_index:
            state_by_index[ri]['structure_type'] = data['structure_type']
            state_by_index[ri]['last_payout_at'] = data['last_payout_at'].isoformat() if data['last_payout_at'] else None
        else:
            state_by_index[ri] = {
                'owner_clan_id': None,
                'strength': 0,
                'structure_type': data['structure_type'],
                'last_payout_at': data['last_payout_at'].isoformat() if data['last_payout_at'] else None,
            }
    guest_trial_enabled = (
        (not current_user.is_authenticated)
        and registration_enabled
        and capture_enabled
    )
    guest_shots_used = _guest_territory_shots_used() if guest_trial_enabled else 0
    if guest_trial_enabled:
        _apply_guest_territory_strength_overlay(state_by_index)
    current_energy = None
    energy_max = None
    avatar_url = None
    clan_flag_url = None
    if user_logged_in and not is_admin and current_user.is_authenticated:
        current_user.ensure_energy_refill()
        current_energy = _user_current_energy_cached(current_user)
        energy_max = current_user.energy
        avatar_url = url_for('static', filename=_avatar_static_filename(current_user.avatar_filename)) if getattr(current_user, 'avatar_filename', None) else None
        if getattr(current_user, 'clan_obj', None) and getattr(current_user.clan_obj, 'flag_filename', None):
            clan_flag_url = url_for('static', filename=_avatar_static_filename(current_user.clan_obj.flag_filename))

    capture_start_time_iso = capture_start_time.isoformat() if capture_start_time else None
    capture_start_time_ms = int(capture_start_time.timestamp() * 1000) if capture_start_time else None
    capture_end_time_ms = int(capture_end_time.timestamp() * 1000) if capture_end_time else None
    featured_update = GameUpdate.query.filter_by(show_on_main=True).order_by(GameUpdate.created_at.desc()).first()
    clan_pending_join_count = 0
    if user_logged_in and not is_admin and getattr(current_user, 'clan_obj', None):
        can_see_join_requests = (
            current_user.clan_obj.owner_id == current_user.id
            or (current_user.clan_rank or CLAN_RANK_VASSAL) in (CLAN_RANK_DUKE, CLAN_RANK_MARQUIS)
        )
        if can_see_join_requests:
            clan_pending_join_count = ClanJoinRequest.query.filter_by(clan_id=current_user.clan_obj.id, status='pending').count()
    # Активные баффы для отображения иконок (только с длительностью; разовые не показываем в списке)
    user_active_buffs = []
    clan_active_buffs = []
    # Баффы областей — один запрос по всем регионам вместо N
    region_indices = [r.region_index for r in regions_config]
    region_active_buffs = get_active_buffs_for_display_by_regions(region_indices)
    if user_logged_in and not is_admin and current_user.is_authenticated:
        user_active_buffs = get_active_buffs_for_display(user_id=current_user.id)
        if clan_id:
            clan_active_buffs = get_active_buffs_for_display(clan_id=clan_id)
    is_clan_owner = False
    clan_marker = None
    if user_logged_in and not is_admin and clan_id and getattr(current_user, 'clan_obj', None):
        is_clan_owner = (
            current_user.clan_obj.owner_id == current_user.id
            or (current_user.clan_rank or CLAN_RANK_VASSAL) == CLAN_RANK_DUKE
        )
        marker_row = ClanTerritoryMarker.query.filter_by(clan_id=clan_id).first()
        if marker_row:
            clan_marker = {'region_index': marker_row.region_index, 'marker_type': marker_row.marker_type}
    latest_world_event = None
    world_events_history = []
    try:
        from territory_events import maybe_generate_world_events, get_latest_event, get_recent_events, serialize_event
        maybe_generate_world_events()
        latest_world_event = serialize_event(get_latest_event())
        world_events_history = get_recent_events(20)
        # Событие могло изменить прочность областей уже после первой выборки состояния карты.
        states = TerritoryRegionState.query.order_by(TerritoryRegionState.region_index).all()
        refreshed_state = {s.region_index: {'owner_clan_id': s.owner_clan_id, 'strength': s.strength} for s in states}
        for ri, data in structures_by_region.items():
            if ri in refreshed_state:
                refreshed_state[ri]['structure_type'] = data['structure_type']
                refreshed_state[ri]['last_payout_at'] = data['last_payout_at'].isoformat() if data['last_payout_at'] else None
            else:
                refreshed_state[ri] = {
                    'owner_clan_id': None,
                    'strength': 0,
                    'structure_type': data['structure_type'],
                    'last_payout_at': data['last_payout_at'].isoformat() if data['last_payout_at'] else None,
                }
        if guest_trial_enabled:
            _apply_guest_territory_strength_overlay(refreshed_state)
        state_by_index = refreshed_state
        if user_logged_in and not is_admin and current_user.is_authenticated:
            current_user.ensure_energy_refill()
            current_energy = _user_current_energy_cached(current_user)
    except Exception:
        db.session.rollback()
        logger.exception('Не удалось подготовить мировые события для страницы карты')
    return render_template(
        'territory_battle.html',
        clans=clans,
        clans_json=clans_json,
        regions_json=regions_json,
        territory_state_json=state_by_index,
        current_user_clan_id=clan_id,
        is_authenticated=can_participate,
        user_logged_in=user_logged_in,
        registration_enabled=registration_enabled,
        capture_enabled=capture_enabled,
        capture_start_time_iso=capture_start_time_iso,
        capture_start_time_ms=capture_start_time_ms,
        capture_end_time_ms=capture_end_time_ms,
        current_energy=current_energy,
        energy_max=energy_max,
        avatar_url=avatar_url,
        clan_flag_url=clan_flag_url,
        clan_pending_join_count=clan_pending_join_count,
        user_active_buffs=user_active_buffs,
        clan_active_buffs=clan_active_buffs,
        region_active_buffs=region_active_buffs,
        is_clan_owner=is_clan_owner,
        clan_marker=clan_marker,
        featured_update=featured_update,
        guest_trial_enabled=guest_trial_enabled,
        guest_shots_used=guest_shots_used,
        guest_shot_limit=GUEST_TERRITORY_SHOT_LIMIT,
        latest_world_event=latest_world_event,
        world_events_history=world_events_history,
    )


@app.route('/api/territory-battle/events')
def api_territory_battle_events():
    """Последнее событие, история и актуальное состояние областей для карты."""
    try:
        from territory_events import (
            maybe_generate_world_events,
            get_latest_event,
            get_recent_events,
            serialize_event,
            serialize_active_effects,
            collect_region_state_payload,
        )
        maybe_generate_world_events()
        latest = serialize_event(get_latest_event())
        history = get_recent_events(20)
        regions = collect_region_state_payload()
        guest_trial_enabled = (
            (not current_user.is_authenticated)
            and get_territory_registration_enabled()
            and get_territory_capture_settings()[0]
        )
        if guest_trial_enabled:
            overlay_state = {
                int(k): {'owner_clan_id': v.get('owner_clan_id'), 'strength': v.get('strength')}
                for k, v in regions.items()
            }
            _apply_guest_territory_strength_overlay(overlay_state)
            regions = {
                str(k): {'owner_clan_id': v.get('owner_clan_id'), 'strength': v.get('strength')}
                for k, v in overlay_state.items()
            }
        player = None
        if current_user.is_authenticated and not getattr(current_user, 'is_admin', False):
            current_user.ensure_energy_refill()
            player = {
                'current_energy': _user_current_energy_cached(current_user),
                'nums_balance': current_user.nums_balance or 0,
            }
            db.session.commit()
        return jsonify({
            'success': True,
            'latest': latest,
            'history': history,
            'regions': regions,
            'active_effects': serialize_active_effects(),
            'player': player,
        })
    except Exception:
        db.session.rollback()
        logger.exception('Не удалось отдать мировые события')
        return jsonify({'success': False, 'error': 'Не удалось загрузить события'}), 500


@app.route('/api/territory/regions')
def api_territory_regions():
    """Список областей для выбора (например, при использовании предмета «на область»)."""
    regions = TerritoryRegionConfig.query.order_by(TerritoryRegionConfig.region_index).all()
    return jsonify([{'region_index': r.region_index, 'display_name': r.display_name or f'Область {r.region_index + 1}'} for r in regions])


@app.route('/api/territory/demogorgons', methods=['GET'])
def api_territory_demogorgons_state():
    """Состояние армии Демогоргонов для отображения на карте."""
    # Подстрахуемся: применим тик логики, даже если фонового планировщика нет
    try:
        _demogorgon_tick()
    except Exception:
        # Ошибку тикера здесь гасим, основное состояние всё равно покажем
        db.session.rollback()

    army = _get_active_demogorgon()
    if not army or not army.is_active or army.health <= 0:
        return jsonify({'active': False})
    state = TerritoryRegionState.query.filter_by(region_index=army.region_index).first()
    region_strength = int(state.strength or 0) if state else 0

    # Иконка армии: сначала пробуем использовать изображение товара, которым она была призвана.
    # Если привязки нет (старые записи) — ищем любой товар типа special/demogorgons и берём его иконку.
    icon_url = None
    try:
        source_item = None
        if getattr(army, 'shop_item', None):
            source_item = army.shop_item
        if not source_item:
            source_item = (
                ShopItem.query.filter(
                    ShopItem.shop_context == SHOP_CONTEXT_TERRITORY,
                    ShopItem.category == SHOP_CATEGORY_SPECIAL,
                    ShopItem.special_type == 'demogorgons',
                ).first()
            )
        if source_item and source_item.image_filename:
            static_path = _avatar_static_filename(source_item.image_filename)
            if static_path:
                icon_url = url_for('static', filename=static_path)
    except Exception:
        icon_url = None
    # Топ кланов по урону (по желанию можно показать в UI)
    top_rows = (
        DemogorgonDamage.query.filter_by(army_id=army.id)
        .order_by(DemogorgonDamage.total_damage.desc())
        .limit(5)
        .all()
    )
    top_clans = []
    for row in top_rows:
        clan = row.clan
        if not clan:
            continue
        top_clans.append({
            'clan_id': clan.id,
            'name': clan.name,
            'damage': row.total_damage,
        })
    return jsonify({
        'active': True,
        'region_index': army.region_index,
        'pos_x': army.pos_x,
        'pos_y': army.pos_y,
        'health': army.health,
        'max_health': army.max_health,
        'region_strength': region_strength,
        'icon_url': icon_url,
        'top_clans': top_clans,
    })


@app.route('/api/territory/demogorgons/task', methods=['POST'])
@login_required
def api_territory_demogorgons_task():
    """Выдать задачу для атаки по армии Демогorgonов. Списывает 1 энергию как при нападении на область."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}, 403)
    # Ограничиваем атакующих теми же настройками, что и битву за территорию
    if not get_territory_registration_enabled():
        return jsonify({'success': False, 'error': 'Регистрация участников отключена'}), 403
    capture_enabled, _, _ = get_territory_capture_settings()
    if not capture_enabled:
        return jsonify({'success': False, 'error': 'Захват областей отключён. Ожидайте времени старта.'}), 403
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Для атаки нужен клан'}), 400

    army = _get_active_demogorgon()
    if not army or not army.is_active:
        return jsonify({'success': False, 'error': 'Армия Демогorgonов не активна'}), 400

    # Списываем 1 энергию (как в api_territory_task)
    current_user.ensure_energy_refill()
    energy_now = _user_current_energy_cached(current_user)
    if energy_now < 1:
        return jsonify({'success': False, 'error': 'Недостаточно энергии: она закончилась. Восстанавливается каждые 30 мин (+20% от макс.), либо её можно купить в лавке личного кабинета.'}), 400
    current_user.current_energy = energy_now - 1
    db.session.commit()
    energy_after = energy_now - 1

    # Берём задачу тем же способом, что и для дуэлей, чтобы корректно работали дроби и спец. форматы
    difficulty = _territory_difficulty_from_level(max(1, current_user.level or 1))
    task, task_dict = _pvp_random_task(difficulty)
    if not task or not task_dict:
        return jsonify({'success': False, 'error': 'Нет доступных задач'}), 404
    db.session.commit()
    return jsonify({'success': True, 'task': task_dict, 'current_energy': energy_after})


@app.route('/api/territory/demogorgons/answer', methods=['POST'])
@login_required
def api_territory_demogorgons_answer():
    """Проверка ответа на задачу и нанесение урона армии Демогorgonов."""
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует'}, 403)
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Для атаки нужен клан'}), 400
    army = _get_active_demogorgon()
    if not army or not army.is_active:
        return jsonify({'success': False, 'error': 'Армия Демогorgonов не активна'}), 400
    data = request.get_json() or {}
    task_id = data.get('task_id')
    answer = data.get('answer')
    if not task_id:
        return jsonify({'success': False, 'error': 'task_id required'}), 400
    task = TerritoryTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': 'Задача не найдена'}), 404
    is_correct = _check_task_answer(task, answer)
    damage_done = 0
    reward_item = None
    attacker_damage = int(current_user.damage or 0)
    if is_correct and army.is_active and army.health > 0:
        # 50% от урона атакующего — урон по армии
        damage_done = max(0, int(attacker_damage * 0.5))
        if damage_done > 0:
            army.health = max(0, army.health - damage_done)
            row = DemogorgonDamage.query.filter_by(army_id=army.id, clan_id=current_user.clan_id).first()
            if not row:
                row = DemogorgonDamage(army_id=army.id, clan_id=current_user.clan_id, total_damage=0)
                db.session.add(row)
            row.total_damage = (row.total_damage or 0) + damage_done
            if random.random() < DEMOGORGON_DAMAGE_DROP_CHANCE:
                drop_purchase = _award_pvp_style_random_shop_item_to_user(current_user)
                if drop_purchase:
                    try:
                        si = drop_purchase.shop_item
                        reward_item = {'id': si.id, 'name': si.name, 'image_filename': si.image_filename}
                        logger.info(
                            "Demogorgon damage drop: user %s awarded item %s (price=%s)",
                            current_user.id, si.id, si.price,
                        )
                    except Exception:
                        pass
            # Если здоровье упало до нуля — сразу завершаем армию (награждение и деактивация)
            if army.health <= 0 and army.is_active:
                _demogorgon_finish(army)
    elif not is_correct and army.is_active and army.health > 0 and attacker_damage > 0:
        # Неверный ответ — армия лечится на 30% урона атакующего, но не выше максимума
        heal = max(0, int(attacker_damage * 0.3))
        if heal > 0:
            army.health = min(int(army.max_health or army.health), int(army.health or 0) + heal)
    newly = []
    if is_correct and damage_done > 0:
        from achievements import increment_counter, COUNTER_DEMOGORGON_HITS
        increment_counter(current_user.id, COUNTER_DEMOGORGON_HITS)
        newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'correct': is_correct,
        'damage_done': damage_done,
        'army_health': army.health,
        'army_max_health': army.max_health,
        'reward_item': reward_item,
        'newly_unlocked': newly,
    })


@app.route('/api/territory-battle/clan-marker', methods=['POST'])
@login_required
def api_territory_battle_clan_marker():
    """Установить или снять метку клана на области (нападение/защита). Создатель клана или Герцог. Одна метка на клан."""
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Нужен клан'}), 403
    clan = Clan.query.get(current_user.clan_id)
    if not clan:
        return jsonify({'success': False, 'error': 'Клан не найден'}), 403
    can_set_marker = (
        clan.owner_id == current_user.id
        or (current_user.clan_rank or CLAN_RANK_VASSAL) == CLAN_RANK_DUKE
    )
    if not can_set_marker:
        return jsonify({'success': False, 'error': 'Только создатель клана или Герцог может выставлять метку'}), 403
    data = request.get_json() or {}
    clear = data.get('clear') is True
    if clear:
        ClanTerritoryMarker.query.filter_by(clan_id=clan.id).delete()
        db.session.commit()
        return jsonify({'success': True, 'clan_marker': None})
    region_index = data.get('region_index')
    marker_type = (data.get('marker_type') or '').strip().lower()
    if marker_type not in ('attack', 'defend'):
        return jsonify({'success': False, 'error': 'Укажите marker_type: attack или defend'}), 400
    try:
        region_index = int(region_index)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректный region_index'}), 400
    config = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
    if not config or config.is_locked:
        return jsonify({'success': False, 'error': 'Область недоступна'}), 400
    region_state = TerritoryRegionState.query.filter_by(region_index=region_index).first()
    region_owned_by_clan = region_state and region_state.owner_clan_id == clan.id
    if region_owned_by_clan and marker_type != 'defend':
        return jsonify({'success': False, 'error': 'На своей области можно выставить только метку «Защита»'}), 400
    if not region_owned_by_clan and marker_type != 'attack':
        return jsonify({'success': False, 'error': 'На чужой или нейтральной области можно выставить только метку «Нападение»'}), 400
    existing = ClanTerritoryMarker.query.filter_by(clan_id=clan.id).first()
    if existing:
        existing.region_index = region_index
        existing.marker_type = marker_type
    else:
        db.session.add(ClanTerritoryMarker(clan_id=clan.id, region_index=region_index, marker_type=marker_type))
    from achievements import increment_counter, COUNTER_MARKERS_SET
    increment_counter(current_user.id, COUNTER_MARKERS_SET)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'clan_marker': {'region_index': region_index, 'marker_type': marker_type},
        'newly_unlocked': newly,
    })


def _can_manage_territory_structures(user):
    """Только создатель клана может строить/разрушать сооружения."""
    if not user or not user.clan_id:
        return False
    clan = Clan.query.get(user.clan_id)
    return clan and clan.owner_id == user.id


@app.route('/api/territory-battle/structure/build', methods=['POST'])
@login_required
def api_territory_battle_structure_build():
    """Построить сооружение на своей области. Только создатель клана."""
    if not _can_manage_territory_structures(current_user):
        return jsonify({'success': False, 'error': 'Только создатель клана может строить сооружения'}), 403
    data = request.get_json() or {}
    region_index = data.get('region_index')
    structure_type = (data.get('structure_type') or '').strip().lower()
    if structure_type not in TERRITORY_STRUCTURE_TYPES:
        return jsonify({'success': False, 'error': 'Укажите тип: village, fortress или castle'}), 400
    try:
        region_index = int(region_index)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректный region_index'}), 400
    region_state = TerritoryRegionState.query.filter_by(region_index=region_index).first()
    if not region_state or region_state.owner_clan_id != current_user.clan_id:
        return jsonify({'success': False, 'error': 'Область не принадлежит вашему клану'}), 400
    existing = TerritoryRegionStructure.query.filter_by(region_index=region_index).first()
    if existing:
        return jsonify({'success': False, 'error': 'На области уже есть сооружение'}), 400
    cost = TERRITORY_STRUCTURE_BUILD_COST.get(structure_type, 0)
    if (current_user.nums_balance or 0) < cost:
        return jsonify({'success': False, 'error': f'Недостаточно Нумов. Нужно {cost}.'}), 400
    config = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
    if not config or config.is_locked:
        return jsonify({'success': False, 'error': 'Область недоступна'}), 400
    current_user.nums_balance = (current_user.nums_balance or 0) - cost
    now = datetime.now()
    db.session.add(TerritoryRegionStructure(region_index=region_index, structure_type=structure_type, last_payout_at=now))
    from achievements import increment_counter, COUNTER_STRUCTURES_BUILT, COUNTER_NUMS_SPENT
    increment_counter(current_user.id, COUNTER_STRUCTURES_BUILT)
    increment_counter(current_user.id, COUNTER_NUMS_SPENT, cost)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({
        'success': True,
        'region_index': region_index,
        'structure_type': structure_type,
        'last_payout_at': now.isoformat(),
        'nums_balance': current_user.nums_balance,
        'newly_unlocked': newly,
    })


@app.route('/api/territory-battle/structure/destroy', methods=['POST'])
@login_required
def api_territory_battle_structure_destroy():
    """Разрушить сооружение на своей области. Только создатель клана."""
    if not _can_manage_territory_structures(current_user):
        return jsonify({'success': False, 'error': 'Только создатель клана может разрушать сооружения'}), 403
    data = request.get_json() or {}
    try:
        region_index = int(data.get('region_index'))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Некорректный region_index'}), 400
    region_state = TerritoryRegionState.query.filter_by(region_index=region_index).first()
    if not region_state or region_state.owner_clan_id != current_user.clan_id:
        return jsonify({'success': False, 'error': 'Область не принадлежит вашему клану'}), 400
    existing = TerritoryRegionStructure.query.filter_by(region_index=region_index).first()
    if not existing:
        return jsonify({'success': False, 'error': 'На области нет сооружения'}), 400
    db.session.delete(existing)
    db.session.commit()
    return jsonify({'success': True, 'region_index': region_index})


@app.route('/api/territory-battle/server-time')
def api_territory_server_time():
    """Текущее время сервера в Unix ms для синхронизации таймера обратного отсчёта."""
    import time
    now = datetime.now()
    offset = now.astimezone().utcoffset()
    offset_min = int(offset.total_seconds() // 60) if offset else 0
    return jsonify({
        'server_time_ms': int(time.time() * 1000),
        'server_hour': now.hour,
        'server_minute': now.minute,
        'server_tz_offset_min': offset_min,
    })


@app.route('/territory-battle/main')
def territory_battle_main_page():
    """Старый URL лендинга — редирект на обучение."""
    return redirect(url_for('territory_battle_rules'))


@app.route('/territory-battle/rules')
def territory_battle_rules():
    """Страница с обучением и правилами битвы за территорию."""
    featured_update = GameUpdate.query.filter_by(show_on_main=True).order_by(GameUpdate.created_at.desc()).first()
    return render_template('territory_battle_rules.html', featured_update=featured_update)


ADS_PER_PAGE = 10


@app.route('/territory-battle/clan-search')
def territory_clan_search_page():
    """Страница «Поиск клана»: объявления о найме (с пагинацией), подача заявки, общий чат."""
    base_ads = ClanRecruitmentAd.query.join(Clan).order_by(ClanRecruitmentAd.created_at.desc())
    ads_total = base_ads.count()
    ads_page = max(1, request.args.get('page', 1, type=int))
    ads_total_pages = max(1, (ads_total + ADS_PER_PAGE - 1) // ADS_PER_PAGE)
    ads_page = min(ads_page, ads_total_pages)
    ads_query = base_ads.offset((ads_page - 1) * ADS_PER_PAGE).limit(ADS_PER_PAGE).all()
    ads = []
    for ad in ads_query:
        clan = ad.clan
        ads.append({
            'id': ad.id,
            'clan_id': clan.id,
            'clan_name': clan.name,
            'flag_url': url_for('static', filename=_avatar_static_filename(clan.flag_filename)) if clan.flag_filename else None,
            'text': ad.text,
        })
    is_clan_owner = False
    my_ad = None
    my_clan_id = None
    user_logged_in = current_user.is_authenticated
    pending_request_clan_id = None
    if user_logged_in:
        if getattr(current_user, 'clan_obj', None) and current_user.clan_obj.owner_id == current_user.id:
            is_clan_owner = True
            my_clan_id = current_user.clan_id
            rec = ClanRecruitmentAd.query.filter_by(clan_id=current_user.clan_id).first()
            if rec:
                my_ad = {'id': rec.id, 'text': rec.text}
        req = ClanJoinRequest.query.filter_by(user_id=current_user.id, status='pending').first()
        if req:
            pending_request_clan_id = req.clan_id
    user_has_no_clan = user_logged_in and (getattr(current_user, 'clan_id', None) is None)
    return render_template(
        'territory_clan_search.html',
        ads=ads,
        ads_page=ads_page,
        ads_total_pages=ads_total_pages,
        ads_total=ads_total,
        is_clan_owner=is_clan_owner,
        my_ad=my_ad,
        my_clan_id=my_clan_id,
        user_logged_in=user_logged_in,
        user_has_no_clan=user_has_no_clan,
        pending_request_clan_id=pending_request_clan_id,
    )


@app.route('/api/territory/clan-search/ads', methods=['GET'])
def api_territory_clan_search_ads():
    """Список объявлений о найме в клан (для всех). Параметры: page, per_page (по умолчанию 10)."""
    per_page = min(max(1, request.args.get('per_page', 10, type=int)), 50)
    page = max(1, request.args.get('page', 1, type=int))
    base = ClanRecruitmentAd.query.join(Clan).order_by(ClanRecruitmentAd.created_at.desc())
    total = base.count()
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    ads_query = base.offset((page - 1) * per_page).limit(per_page).all()
    ads = []
    for ad in ads_query:
        clan = ad.clan
        ads.append({
            'id': ad.id,
            'clan_id': clan.id,
            'clan_name': clan.name,
            'flag_url': url_for('static', filename=_avatar_static_filename(clan.flag_filename)) if clan.flag_filename else None,
            'text': ad.text,
        })
    return jsonify({'ads': ads, 'page': page, 'total_pages': total_pages, 'total': total})


@app.route('/api/territory/clan-search/ad', methods=['POST'])
@login_required
def api_territory_clan_search_ad_post():
    """Разместить или обновить объявление о найме (только владелец клана)."""
    if not getattr(current_user, 'clan_obj', None) or current_user.clan_obj.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только владелец клана может размещать объявление'}), 403
    data = request.get_json() or {}
    text = (data.get('text') or '').strip()
    if len(text) > 100:
        return jsonify({'success': False, 'error': 'Текст не должен превышать 100 символов'}), 400
    if not text:
        return jsonify({'success': False, 'error': 'Введите текст объявления'}), 400
    clan_id = current_user.clan_id
    ad = ClanRecruitmentAd.query.filter_by(clan_id=clan_id).first()
    if ad:
        ad.text = text
    else:
        ad = ClanRecruitmentAd(clan_id=clan_id, text=text)
        db.session.add(ad)
    db.session.commit()
    return jsonify({'success': True, 'ad': {'id': ad.id, 'text': ad.text}})


@app.route('/api/territory/clan-search/ad', methods=['DELETE'])
@login_required
def api_territory_clan_search_ad_delete():
    """Удалить объявление о найме (только владелец клана)."""
    if not getattr(current_user, 'clan_obj', None) or current_user.clan_obj.owner_id != current_user.id:
        return jsonify({'success': False, 'error': 'Только владелец клана может удалять объявление'}), 403
    ad = ClanRecruitmentAd.query.filter_by(clan_id=current_user.clan_id).first()
    if not ad:
        return jsonify({'success': False, 'error': 'Объявление не найдено'}), 404
    db.session.delete(ad)
    db.session.commit()
    return jsonify({'success': True})


CLAN_SEARCH_CHAT_COOLDOWN_SECONDS = 300  # 5 минут


@app.route('/api/territory/clan-search/chat', methods=['GET'])
def api_territory_clan_search_chat_list():
    """Список сообщений общего чата. limit (по умолчанию 20), before_id (подгрузить старые), after_id (только новые)."""
    limit = min(int(request.args.get('limit', 20)), 100)
    before_id = request.args.get('before_id', type=int)
    after_id = request.args.get('after_id', type=int)
    base = ClanSearchChatMessage.query

    if after_id:
        messages = base.filter(ClanSearchChatMessage.id > after_id).order_by(ClanSearchChatMessage.id.asc()).all()
        items = [
            {'id': m.id, 'user_id': m.user_id, 'author_name': m.user.character_name or m.user.username,
             'text': filter_chat_text(m.text), 'created_at': m.created_at.isoformat() if m.created_at else None}
            for m in messages
        ]
        return jsonify({'success': True, 'messages': items})
    if before_id:
        messages = base.filter(ClanSearchChatMessage.id < before_id).order_by(
            ClanSearchChatMessage.id.desc()
        ).limit(limit + 1).all()
        has_more = len(messages) > limit
        messages = list(reversed(messages[:limit]))
        items = [
            {'id': m.id, 'user_id': m.user_id, 'author_name': m.user.character_name or m.user.username,
             'text': filter_chat_text(m.text), 'created_at': m.created_at.isoformat() if m.created_at else None}
            for m in messages
        ]
        return jsonify({'success': True, 'messages': items, 'has_more': has_more})
    total = base.count()
    messages = base.order_by(ClanSearchChatMessage.id.desc()).limit(limit).all()
    messages = list(reversed(messages))
    items = [
        {'id': m.id, 'user_id': m.user_id, 'author_name': m.user.character_name or m.user.username,
         'text': filter_chat_text(m.text), 'created_at': m.created_at.isoformat() if m.created_at else None}
        for m in messages
    ]
    return jsonify({'success': True, 'messages': items, 'has_more': total > limit})


@app.route('/api/territory/clan-search/chat', methods=['POST'])
@login_required
def api_territory_clan_search_chat_send():
    """Отправить сообщение в общий чат. Не чаще 1 раза в 5 минут, до 100 символов."""
    data = request.get_json() or request.form
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'success': False, 'error': 'Текст сообщения не может быть пустым'}), 400
    if len(text) > 100:
        return jsonify({'success': False, 'error': 'Сообщение не должно превышать 100 символов'}), 400
    text = filter_chat_text(text)
    now = datetime.now()
    last = ClanSearchChatMessage.query.filter_by(user_id=current_user.id).order_by(
        ClanSearchChatMessage.created_at.desc()
    ).first()
    if last and last.created_at:
        delta = (now - last.created_at).total_seconds()
        if delta < CLAN_SEARCH_CHAT_COOLDOWN_SECONDS:
            wait = int(CLAN_SEARCH_CHAT_COOLDOWN_SECONDS - delta)
            return jsonify({
                'success': False,
                'error': 'Не чаще одного сообщения в 5 минут. Подождите {} сек.'.format(wait),
                'wait_seconds': wait,
            }), 400
    msg = ClanSearchChatMessage(user_id=current_user.id, text=text)
    db.session.add(msg)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': {
            'id': msg.id,
            'user_id': msg.user_id,
            'author_name': current_user.character_name or current_user.username,
            'text': msg.text,
            'created_at': msg.created_at.isoformat() if msg.created_at else None,
        }
    })


RATING_PAGE_SIZE = 20


def _equipment_slots_public_dict(user_id: int) -> dict:
    """Надетое снаряжение пользователя для публичного профиля (как в api_cabinet_equipment_state)."""
    slots: dict[str, dict] = {}
    rows = (
        UserEquipment.query
        .join(UserShopPurchase, UserEquipment.purchase_id == UserShopPurchase.id)
        .join(ShopItem, UserShopPurchase.shop_item_id == ShopItem.id)
        .filter(
            UserEquipment.user_id == user_id,
            ShopItem.category == SHOP_CATEGORY_EQUIPMENT,
        )
        .all()
    )
    for ue in rows:
        item = ue.purchase.shop_item if ue.purchase else None
        if not item:
            continue
        static_path = _avatar_static_filename(item.image_filename) if item.image_filename else None
        pur = ue.purchase
        wlv = _weapon_enchant_level_clamped(getattr(pur, 'weapon_enchant_level', 0)) if pur else 0
        is_weapon = (item.equipment_slot or '').strip().lower() == 'weapon'
        slots[ue.slot] = {
            'purchase_id': ue.purchase_id,
            'item_id': item.id,
            'name': item.name,
            'image_url': url_for('static', filename=static_path) if static_path else None,
            'weapon_enchant_level': wlv if is_weapon else 0,
            'enchant_overlay_url': _weapon_enchant_overlay_url(wlv) if is_weapon and wlv > 0 else None,
        }
    return slots


@app.route('/api/rating/user/<int:user_id>/profile')
def api_rating_user_profile(user_id):
    """Публичный профиль игрока для страницы рейтинга (без логина)."""
    u = User.query.get(user_id)
    if not u:
        return jsonify({'success': False, 'error': 'Пользователь не найден'}), 404

    slots = _equipment_slots_public_dict(u.id)
    stats_row = UserTerritoryStats.query.filter_by(user_id=u.id).first()
    t_dmg = (stats_row.total_damage_dealt or 0) if stats_row else 0
    t_inf = (stats_row.total_influence_points or 0) if stats_row else 0
    pvp_wins = db.session.query(func.count(PvPDuel.id)).filter(
        PvPDuel.status == 'finished',
        PvPDuel.winner_id == u.id,
    ).scalar() or 0

    clan_payload = None
    if u.clan_id:
        clan = u.clan_obj
        if clan:
            clan_payload = {
                'id': clan.id,
                'name': clan.name,
                'flag_url': url_for('static', filename=_avatar_static_filename(clan.flag_filename)) if clan.flag_filename else None,
            }

    avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if getattr(u, 'avatar_filename', None) else None
    try:
        bonuses = _get_equipment_bonuses(u.id)
    except Exception:
        bonuses = {}
    if not isinstance(bonuses, dict):
        bonuses = {}

    achievements_unlocked = UserAchievement.query.filter_by(user_id=u.id).count()

    from abilities import get_user_ability_class, BRANCH_BY_ID
    chosen_class = get_user_ability_class(u)
    chosen_class_info = BRANCH_BY_ID.get(chosen_class) if chosen_class else None

    return jsonify({
        'success': True,
        'user': {
            'id': u.id,
            'display_name': u.character_name or u.username,
            'avatar_url': avatar_url,
            'level': u.level or 1,
            'experience': u.experience or 0,
            'xp_in_current_level': u.xp_in_current_level,
            'xp_needed_for_next_level': u.xp_needed_for_next_level,
            'damage_skill': u.damage_skill or 0,
            'defense_skill': u.defense_skill or 0,
            'energy_skill': u.energy_skill or 0,
            'clan': clan_payload,
            'clan_rank': u.clan_rank,
            'clan_title': u.clan_title,
            'territory_damage': int(t_dmg),
            'territory_influence': int(t_inf),
            'territory_score': int(t_dmg + t_inf),
            'pvp_wins': int(pvp_wins),
            'achievements_unlocked': int(achievements_unlocked),
            'created_at': u.created_at.isoformat() if u.created_at else None,
            'ability_class': chosen_class,
            'ability_class_name': chosen_class_info['name'] if chosen_class_info else None,
            'ability_class_icon': chosen_class_info['icon'] if chosen_class_info else None,
            'ability_class_color': chosen_class_info['color'] if chosen_class_info else None,
        },
        'slots': slots,
        'stats': {
            'damage': u.damage,
            'defense': u.defense,
            'max_energy': u.energy,
            'current_energy': u.current_energy_value,
            'xp_bonus_pct': float(bonuses.get('xp_pct', 0.0) or 0.0),
            'nums_bonus_pct': float(bonuses.get('nums_pct', 0.0) or 0.0),
            'damage_add': float(bonuses.get('damage_add', 0.0) or 0.0),
            'defense_add': float(bonuses.get('defense_add', 0.0) or 0.0),
            'max_energy_add': float(bonuses.get('max_energy_add', 0.0) or 0.0),
        },
    })


@app.route('/game-rating')
def game_rating_page():
    """Рейтинг: выбор вкладки (топ кланов / топ PvE / топ PvP) с пагинацией по 20 записей."""
    tab = request.args.get('tab', 'clans')
    if tab not in ('clans', 'pve', 'pvp'):
        tab = 'clans'
    page = max(1, request.args.get('page', 1, type=int))

    if tab == 'clans':
        # Все кланы: территория (убыв.), при равенстве — сумма урона+защиты участников (убыв.)
        all_clans_territory = db.session.query(
            Clan.id,
            func.coalesce(func.count(TerritoryRegionState.region_index), 0).label('territory_count')
        ).outerjoin(TerritoryRegionState, Clan.id == TerritoryRegionState.owner_clan_id).group_by(Clan.id).all()

        score_expr = func.coalesce(UserTerritoryStats.total_damage_dealt, 0) + func.coalesce(UserTerritoryStats.total_influence_points, 0)
        clan_scores_rows = db.session.query(
            User.clan_id,
            func.coalesce(func.sum(score_expr), 0).label('clan_score')
        ).outerjoin(UserTerritoryStats, User.id == UserTerritoryStats.user_id).filter(
            User.clan_id.isnot(None)
        ).group_by(User.clan_id).all()
        clan_score_by_id = {row[0]: int(row[1] or 0) for row in clan_scores_rows}

        sorted_clans = sorted(
            all_clans_territory,
            key=lambda r: (r[1], clan_score_by_id.get(r[0], 0)),
            reverse=True
        )
        total_items = len(sorted_clans)
        total_pages = max(1, (total_items + RATING_PAGE_SIZE - 1) // RATING_PAGE_SIZE)
        page = min(page, total_pages)
        start = (page - 1) * RATING_PAGE_SIZE
        page_clans = sorted_clans[start:start + RATING_PAGE_SIZE]
        clan_ids = [r[0] for r in page_clans]

        clans = Clan.query.filter(Clan.id.in_(clan_ids)).all() if clan_ids else []
        clan_by_id = {c.id: c for c in clans}

        score_expr = func.coalesce(UserTerritoryStats.total_damage_dealt, 0) + func.coalesce(UserTerritoryStats.total_influence_points, 0)
        all_members = db.session.query(User, UserTerritoryStats).outerjoin(
            UserTerritoryStats, User.id == UserTerritoryStats.user_id
        ).filter(User.clan_id.in_(clan_ids)).order_by(User.clan_id, score_expr.desc()).all() if clan_ids else []

        top_per_clan = {}
        for u, stats in all_members:
            cid = u.clan_id
            if cid not in top_per_clan:
                top_per_clan[cid] = []
            if len(top_per_clan[cid]) < 10:
                top_per_clan[cid].append((u, stats))

        clans_data = []
        for clan_id, territory_count in page_clans:
            clan = clan_by_id.get(clan_id)
            if not clan:
                continue
            flag_url = url_for('static', filename=_avatar_static_filename(clan.flag_filename)) if clan.flag_filename else None
            members_data = []
            for u, stats in top_per_clan.get(clan_id, []):
                avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if getattr(u, 'avatar_filename', None) else None
                dmg = (stats.total_damage_dealt or 0) if stats else 0
                inf = (stats.total_influence_points or 0) if stats else 0
                members_data.append({
                    'id': u.id,
                    'character_name': u.character_name or u.username,
                    'level': u.level or 1,
                    'avatar_url': avatar_url,
                    'total_damage_dealt': dmg,
                    'total_influence_points': inf,
                })
            clans_data.append({
                'id': clan.id,
                'name': clan.name,
                'flag_url': flag_url,
                'territory_count': territory_count,
                'members': members_data,
            })

        return render_template(
            'game_rating.html',
            tab=tab,
            clans_data=clans_data,
            page=page,
            total_pages=total_pages,
            total_items=total_items,
            pve_items=None,
            pvp_items=None,
        )

    if tab == 'pve':
        # Все пользователи по (total_damage_dealt + total_influence_points) убыв.
        score_expr = func.coalesce(UserTerritoryStats.total_damage_dealt, 0) + func.coalesce(UserTerritoryStats.total_influence_points, 0)
        q = db.session.query(User, UserTerritoryStats).outerjoin(
            UserTerritoryStats, User.id == UserTerritoryStats.user_id
        ).order_by(score_expr.desc())
        total_items = q.count()
        total_pages = max(1, (total_items + RATING_PAGE_SIZE - 1) // RATING_PAGE_SIZE)
        page = min(page, total_pages)
        offset = (page - 1) * RATING_PAGE_SIZE
        rows = q.offset(offset).limit(RATING_PAGE_SIZE).all()

        pve_items = []
        for idx, (u, stats) in enumerate(rows):
            dmg = (stats.total_damage_dealt or 0) if stats else 0
            inf = (stats.total_influence_points or 0) if stats else 0
            avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if getattr(u, 'avatar_filename', None) else None
            pve_items.append({
                'rank': offset + idx + 1,
                'id': u.id,
                'character_name': u.character_name or u.username,
                'level': u.level or 1,
                'avatar_url': avatar_url,
                'total_damage_dealt': dmg,
                'total_influence_points': inf,
                'total_score': dmg + inf,
                'clan_rank': u.clan_rank,
                'clan_title': u.clan_title,
            })

        return render_template(
            'game_rating.html',
            tab=tab,
            clans_data=[],
            page=page,
            total_pages=total_pages,
            total_items=total_items,
            pve_items=pve_items,
            pvp_items=None,
        )

    # tab == 'pvp': по числу выигранных дуэлей
    wins_subq = db.session.query(
        PvPDuel.winner_id,
        func.count(PvPDuel.id).label('wins')
    ).filter(
        PvPDuel.status == 'finished',
        PvPDuel.winner_id.isnot(None)
    ).group_by(PvPDuel.winner_id).subquery()

    q = db.session.query(User, func.coalesce(wins_subq.c.wins, 0).label('wins')).outerjoin(
        wins_subq, User.id == wins_subq.c.winner_id
    ).order_by(func.coalesce(wins_subq.c.wins, 0).desc(), User.id.asc())
    total_items = q.count()
    total_pages = max(1, (total_items + RATING_PAGE_SIZE - 1) // RATING_PAGE_SIZE)
    page = min(page, total_pages)
    offset = (page - 1) * RATING_PAGE_SIZE
    rows = q.offset(offset).limit(RATING_PAGE_SIZE).all()

    pvp_items = []
    for idx, (u, wins) in enumerate(rows):
        avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if getattr(u, 'avatar_filename', None) else None
        pvp_items.append({
            'rank': offset + idx + 1,
            'id': u.id,
            'character_name': u.character_name or u.username,
            'level': u.level or 1,
            'avatar_url': avatar_url,
            'wins': int(wins or 0),
            'clan_rank': u.clan_rank,
            'clan_title': u.clan_title,
        })

    return render_template(
        'game_rating.html',
        tab=tab,
        clans_data=[],
        page=page,
        total_pages=total_pages,
        total_items=total_items,
        pve_items=None,
        pvp_items=pvp_items,
    )


@app.route('/territory-battle/clans-top')
def territory_clans_top():
    """Редирект на страницу рейтинга, вкладка «Топ кланов»."""
    return redirect(url_for('game_rating_page', tab='clans', page=1))


def _normalize_answer(s):
    return re.sub(r'\s+', ' ', str(s).strip().lower()) if s else ''


def _answers_equal(user_answer, correct_answer):
    """Сравнение ответов: строки и числовые (в т.ч. десятичные с . или ,)."""
    u = _normalize_answer(user_answer)
    c = _normalize_answer(correct_answer)
    if u == c:
        return True
    try:
        u_n = float(u.replace(',', '.'))
        c_n = float(c.replace(',', '.'))
        return abs(u_n - c_n) < 1e-9
    except (ValueError, TypeError):
        return False


def _check_task_answer(task, answer):
    """Проверка ответа на задачу (та же логика, что в битве за территорию). Возвращает bool."""
    if task.title == 'Основное свойство дроби' and task.correct_answer and '|' in task.correct_answer:
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            user_parts = [p.strip() for p in (answer or '').split('|')]
            if len(correct_parts) >= 3:
                correct_num, correct_den = correct_parts[1], correct_parts[2]
            elif len(correct_parts) == 2:
                correct_num, correct_den = correct_parts[0], correct_parts[1]
            else:
                correct_num, correct_den = '', ''
            if len(user_parts) >= 3:
                user_num, user_den = user_parts[1], user_parts[2]
            elif len(user_parts) == 2:
                user_num, user_den = user_parts[0], user_parts[1]
            else:
                user_num, user_den = '', ''
            try:
                u_n, u_d = int(user_num or 0), int(user_den or 0)
                c_n, c_d = int(correct_num or 0), int(correct_den or 0)
                return u_d > 0 and c_d > 0 and u_n == c_n and u_d == c_d
            except (ValueError, TypeError):
                return user_num == correct_num and user_den == correct_den
        except Exception:
            return False
    if task.title == 'Общий знаменатель' and task.correct_answer and task.correct_answer.count('|') >= 3:
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            user_parts = [p.strip() for p in (answer or '').split('|')]
            if len(correct_parts) >= 4 and len(user_parts) >= 4:
                try:
                    return (
                        int(user_parts[0] or 0) == int(correct_parts[0] or 0)
                        and int(user_parts[1] or 0) == int(correct_parts[1] or 0)
                        and int(user_parts[2] or 0) == int(correct_parts[2] or 0)
                        and int(user_parts[3] or 0) == int(correct_parts[3] or 0)
                    )
                except (ValueError, TypeError):
                    return (
                        user_parts[0] == correct_parts[0] and user_parts[1] == correct_parts[1]
                        and user_parts[2] == correct_parts[2] and user_parts[3] == correct_parts[3]
                    )
            return False
        except Exception:
            return False
    if (task.title in ('Сложение и вычитание дробей', 'Умножение и деление дробей', 'Смешанные числа') or
            (task.correct_answer and task.correct_answer.count('|') == 2 and len(task.correct_answer.split('|')) == 3)):
        if not task.correct_answer or task.correct_answer.count('|') < 2:
            return _normalize_answer(answer) == _normalize_answer(task.correct_answer)
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            if len(correct_parts) < 3:
                return _normalize_answer(answer) == _normalize_answer(task.correct_answer)
            user_parts = [p.strip() for p in (answer or '').split('|')]
            if len(user_parts) == 2:
                user_parts = ['0', user_parts[0], user_parts[1]]
            if len(user_parts) >= 3:
                try:
                    return (
                        int(user_parts[0] or 0) == int(correct_parts[0] or 0)
                        and int(user_parts[1] or 0) == int(correct_parts[1] or 0)
                        and int(user_parts[2] or 0) == int(correct_parts[2] or 0)
                    )
                except (ValueError, TypeError, IndexError):
                    return False
            return False
        except Exception:
            return False
    if task.title == 'Правильные/неправильные дроби' and task.correct_answer and '|' in task.correct_answer:
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            user_parts = [p.strip() for p in (answer or '').split('|')]
            if len(correct_parts) == 3:
                try:
                    return (
                        int(user_parts[0] or 0) == int(correct_parts[0] or 0)
                        and int(user_parts[1] or 0) == int(correct_parts[1] or 0)
                        and int(user_parts[2] or 0) == int(correct_parts[2] or 0)
                    )
                except (ValueError, TypeError, IndexError):
                    return False
            elif len(correct_parts) == 2:
                if len(user_parts) >= 3:
                    user_num, user_den = user_parts[1], user_parts[2]
                elif len(user_parts) == 2:
                    user_num, user_den = user_parts[0], user_parts[1]
                else:
                    user_num, user_den = '', ''
                try:
                    return (
                        int(user_num or 0) == int(correct_parts[0] or 0)
                        and int(user_den or 0) == int(correct_parts[1] or 0)
                        and int(user_den or 0) > 0
                    )
                except (ValueError, TypeError):
                    return False
            return False
        except Exception:
            return False
    return _answers_equal(answer, task.correct_answer)


def _territory_difficulty_from_level(level: int) -> int:
    """Определить уровень сложности (1–3) по уровню игрока."""
    if level < 10:
        return 1
    if level <= 20:
        return 2
    return 3


# Имя генератора (из БД) -> функция(difficulty) -> задача или None
TERRITORY_GENERATOR_BY_NAME = {
    'Вычисления': lambda d: generate_territory_computations(difficulty=d) if generate_territory_computations else None,
    'Уравнения': lambda d: generate_equation_task(difficulty=d) if generate_equation_task else None,
    'НОД и НОК': lambda d: generate_territory_gcd_lcm_task(difficulty=d) if generate_territory_gcd_lcm_task else None,
    'Основное свойство дроби': lambda d: generate_fraction_property_task(difficulty=d) if generate_fraction_property_task else None,
    'Общий знаменатель': lambda d: generate_common_denominator_task(difficulty=d) if generate_common_denominator_task else None,
    'Правильные/неправильные дроби': lambda d: generate_proper_improper_fraction_task(difficulty=d) if generate_proper_improper_fraction_task else None,
    'Сложение и вычитание дробей': lambda d: generate_add_sub_fractions_task(difficulty=d) if generate_add_sub_fractions_task else None,
    'Умножение и деление дробей': lambda d: generate_mul_div_fractions_task(difficulty=d) if generate_mul_div_fractions_task else None,
    'Задачи на движение': lambda d: generate_territory_motion_task(difficulty=d) if generate_territory_motion_task else None,
    'Задачи на дроби': lambda d: generate_territory_fraction_word_task(difficulty=d) if generate_territory_fraction_word_task else None,
    'сумма/разность и части': lambda d: generate_territory_two_unknowns_task(difficulty=d) if generate_territory_two_unknowns_task else None,
    'Геометрия': lambda d: generate_territory_geometry_task(difficulty=d) if generate_territory_geometry_task else None,
    'Величины': lambda d: generate_territory_quantities_task(difficulty=d) if generate_territory_quantities_task else None,
    'Проценты': lambda d: generate_territory_percent_task(difficulty=d) if generate_territory_percent_task else None,
    'Выражения с переменными': lambda d: generate_territory_variable_expr_task(difficulty=d) if generate_territory_variable_expr_task else None,
    'Несколько действий с дробями': lambda d: generate_territory_multi_frac_task(difficulty=d) if generate_territory_multi_frac_task else None,
    'Смешанные числа': lambda d: generate_mixed_numbers_task(difficulty=d) if generate_mixed_numbers_task else None,
    'Совместная работа': lambda d: generate_joint_work_task(difficulty=d) if generate_joint_work_task else None,
    'Перевод дробей': lambda d: generate_decimal_fraction_conversion(difficulty=d) if generate_decimal_fraction_conversion else None,
    'Сложение и вычитание десятичных': lambda d: generate_decimal_add_sub(difficulty=d) if generate_decimal_add_sub else None,
    'Умножение и деление десятичных': lambda d: generate_decimal_mul_div(difficulty=d) if generate_decimal_mul_div else None,
    'Задачи на десятичные дроби': lambda d: generate_decimal_word_tasks(difficulty=d) if generate_decimal_word_tasks else None,
}


def _user_current_energy_cached(user):
    """Текущая энергия пользователя без повторного вызова ensure_energy_refill (вызывать после одного refill)."""
    return max(0, user.current_energy if user.current_energy is not None else user.energy)


def _territory_generate_task_dict(region_index, difficulty):
    """Сгенерировать задачу для области. Возвращает (task, task_dict) или (None, None)."""
    if region_index is not None:
        cfg = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
        if cfg and cfg.task_generator_id:
            gen = TaskGenerator.query.get(cfg.task_generator_id)
            if gen and gen.name and gen.name.strip() in TERRITORY_GENERATOR_BY_NAME:
                gen_fn = TERRITORY_GENERATOR_BY_NAME[gen.name.strip()]
                if gen_fn:
                    try:
                        gen_task = gen_fn(difficulty)
                        if gen_task:
                            task = TerritoryTask(
                                title=gen_task.get('title', 'Задача'),
                                text=gen_task.get('description', ''),
                                correct_answer=gen_task.get('correct_answer', ''),
                                xp_reward=gen_task.get('points', 20)
                            )
                            db.session.add(task)
                            db.session.commit()
                            task_dict = task.to_dict_public()
                            if gen_task.get('answer_type'):
                                task_dict['answer_type'] = gen_task['answer_type']
                            if gen_task.get('display_frac1'):
                                task_dict['display_frac1'] = gen_task['display_frac1']
                            if gen_task.get('display_frac2'):
                                task_dict['display_frac2'] = gen_task['display_frac2']
                            if gen_task.get('display_frac'):
                                task_dict['display_frac'] = gen_task['display_frac']
                            if gen_task.get('display_operator') is not None:
                                task_dict['display_operator'] = gen_task['display_operator']
                            if 'int_part_zero' in gen_task:
                                task_dict['int_part_zero'] = gen_task['int_part_zero']
                            if gen_task.get('multi_frac_expression'):
                                task_dict['multi_frac_expression'] = True
                            if gen_task.get('answer_hint'):
                                task_dict['answer_hint'] = gen_task['answer_hint']
                            if gen_task.get('display_kind'):
                                task_dict['display_kind'] = gen_task['display_kind']
                            return task, task_dict
                    except Exception as e:
                        logger.exception('Ошибка генерации задачи для области %s (генератор %s): %s',
                                         region_index, gen.name, e)
    task, task_dict = _pvp_random_task(difficulty)
    if not task or not task_dict:
        return None, None
    db.session.commit()
    return task, task_dict


def _guest_territory_task_response():
    """Выдать задачу гостю для пробного выстрела. Энергия не списывается, лимит — сессия."""
    if not _guest_territory_trial_allowed():
        return jsonify({'success': False, 'error': 'Войдите для участия в битве.'}), 403
    if _guest_territory_shots_left() <= 0:
        return _guest_territory_need_register_response()
    region_index = request.args.get('region_index', type=int)
    if region_index is not None:
        cfg = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
        if cfg and cfg.is_locked:
            return jsonify({'success': False, 'error': 'Область закрыта'}), 400
    difficulty = _territory_difficulty_from_level(1)
    task, task_dict = _territory_generate_task_dict(region_index, difficulty)
    if not task or not task_dict:
        return jsonify({'success': False, 'error': 'Нет доступных задач'}), 404
    session[GUEST_TERRITORY_PENDING_TASK_SESSION_KEY] = {
        'task_id': task.id,
        'region_index': region_index,
    }
    session.modified = True
    shots_used = _guest_territory_shots_used()
    return jsonify({
        'success': True,
        'task': task_dict,
        'guest_trial': True,
        'guest_shots_used': shots_used,
        'guest_shots_left': _guest_territory_shots_left(),
        'guest_shot_limit': GUEST_TERRITORY_SHOT_LIMIT,
    })


def _guest_territory_apply_action():
    """Пробный выстрел гостя: проверка ответа и локальный урон без записи в карту битвы."""
    if not _guest_territory_trial_allowed():
        return jsonify({'success': False, 'error': 'Войдите для участия в битве.'}), 403
    if _guest_territory_shots_left() <= 0:
        return _guest_territory_need_register_response()
    data = request.get_json() or {}
    region_index = data.get('region_index')
    task_id = data.get('task_id')
    answer = data.get('answer')
    if region_index is None or task_id is None:
        return jsonify({'success': False, 'error': 'region_index, task_id required'}), 400
    region_index = int(region_index)
    task_id = int(task_id)
    pending = session.get(GUEST_TERRITORY_PENDING_TASK_SESSION_KEY) or {}
    if not isinstance(pending, dict) or pending.get('task_id') != task_id:
        return jsonify({'success': False, 'error': 'Сначала зарядите орудие.'}), 400
    pending_region = pending.get('region_index')
    if pending_region is not None and int(pending_region) != region_index:
        return jsonify({'success': False, 'error': 'Задание выдано для другой области.'}), 400
    cfg = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
    if cfg and cfg.is_locked:
        return jsonify({'success': False, 'error': 'Region is locked'}), 400
    task = TerritoryTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': 'Задача не найдена'}), 404
    correct = _check_task_answer(task, answer)
    state = TerritoryRegionState.query.filter_by(region_index=region_index).first()
    owner_clan_id = state.owner_clan_id if state else None
    real_strength = state.strength if state else 0
    visual_strength = _guest_territory_display_strength(region_index, real_strength)
    attack_struct_mult, _defend_struct_mult = _structure_combat_multipliers_for_region(region_index)
    power = max(1, int(round(USER_BASE_DAMAGE * attack_struct_mult)))
    if correct:
        visual_strength = max(0, visual_strength - power)
        overlay = session.get(GUEST_TERRITORY_STRENGTH_SESSION_KEY) or {}
        if not isinstance(overlay, dict):
            overlay = {}
        overlay[str(region_index)] = visual_strength
        session[GUEST_TERRITORY_STRENGTH_SESSION_KEY] = overlay
    shots_used = _guest_territory_shots_used() + 1
    session[GUEST_TERRITORY_SHOTS_SESSION_KEY] = shots_used
    session.pop(GUEST_TERRITORY_PENDING_TASK_SESSION_KEY, None)
    session.modified = True
    shots_left = max(0, GUEST_TERRITORY_SHOT_LIMIT - shots_used)
    return jsonify({
        'success': True,
        'correct': bool(correct),
        'owner_clan_id': owner_clan_id,
        'strength': visual_strength,
        'power': power,
        'is_attack': True,
        'guest_trial': True,
        'guest_shots_used': shots_used,
        'guest_shots_left': shots_left,
        'guest_shot_limit': GUEST_TERRITORY_SHOT_LIMIT,
        'guest_need_register': shots_left <= 0,
        'player_damage': USER_BASE_DAMAGE,
    })


@app.route('/api/territory-battle/task')
def api_territory_task():
    """Выдать задачу для битвы за территорию. Списывает 1 энергию при выдаче (при открытии модалки). Гостю — пробная задача без энергии."""
    if not current_user.is_authenticated:
        return _guest_territory_task_response()
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует в битве'}), 403
    if not get_territory_registration_enabled():
        return jsonify({'success': False, 'error': 'Регистрация участников отключена'}), 403
    capture_enabled, _, _ = get_territory_capture_settings()
    if not capture_enabled:
        return jsonify({'success': False, 'error': 'Захват областей отключён. Ожидайте времени старта.'}), 403
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Для участия нужен клан'}), 400
    current_user.ensure_energy_refill()
    energy_now = _user_current_energy_cached(current_user)
    if energy_now < 1:
        return jsonify({'success': False, 'error': 'Недостаточно энергии: она закончилась. Восстанавливается каждые 30 мин (+20% от макс.), либо её можно купить в лавке личного кабинета.'}), 400
    current_user.current_energy = energy_now - 1
    db.session.commit()
    energy_after = energy_now - 1

    region_index = request.args.get('region_index', type=int)
    difficulty = _territory_difficulty_from_level(current_user.level or 1)
    task, task_dict = _territory_generate_task_dict(region_index, difficulty)
    if not task or not task_dict:
        return jsonify({'success': False, 'error': 'Нет доступных задач'}), 404
    return jsonify({
        'success': True,
        'task': task_dict,
        'current_energy': energy_after
    })


@app.route('/api/territory-battle/apply-action', methods=['POST'])
def api_territory_apply_action():
    """Проверить ответ, начислить опыт, применить урон/влияние по области. Гость — пробный выстрел."""
    if not current_user.is_authenticated:
        return _guest_territory_apply_action()
    if current_user.is_admin:
        return jsonify({'success': False, 'error': 'Администратор не участвует в битве'}), 403
    if not get_territory_registration_enabled():
        return jsonify({'success': False, 'error': 'Регистрация участников отключена'}), 403
    capture_enabled, _, _ = get_territory_capture_settings()
    if not capture_enabled:
        return jsonify({'success': False, 'error': 'Захват областей отключён. Ожидайте времени старта.'}), 403
    data = request.get_json() or {}
    region_index = data.get('region_index')
    task_id = data.get('task_id')
    answer = data.get('answer')
    if region_index is None or task_id is None:
        return jsonify({'success': False, 'error': 'region_index, task_id required'}), 400
    region_index = int(region_index)
    if not current_user.clan_id:
        return jsonify({'success': False, 'error': 'Для участия в битве нужен клан'}), 400
    current_user.ensure_energy_refill()
    current_energy = _user_current_energy_cached(current_user)
    stats = current_user.get_territory_stats()
    task = TerritoryTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': 'Задача не найдена'}), 404
    # Ответ-дробь: только числитель и знаменатель (num|den); в БД может быть старый формат int|num|den
    if task.title == 'Основное свойство дроби' and task.correct_answer and '|' in task.correct_answer:
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            user_parts = [p.strip() for p in (answer or '').split('|')]
            # Из эталона: старый формат "0|6|7" -> числитель и знаменатель (индексы 1 и 2)
            if len(correct_parts) >= 3:
                correct_num, correct_den = correct_parts[1], correct_parts[2]
            elif len(correct_parts) == 2:
                correct_num, correct_den = correct_parts[0], correct_parts[1]
            else:
                correct_num, correct_den = '', ''
            # Ответ пользователя: только числитель и знаменатель (два поля)
            if len(user_parts) >= 3:
                user_num, user_den = user_parts[1], user_parts[2]
            elif len(user_parts) == 2:
                user_num, user_den = user_parts[0], user_parts[1]
            else:
                user_num, user_den = '', ''
            # Сравниваем как числа (чтобы "6" и "06" засчитывались)
            try:
                u_n, u_d = int(user_num or 0), int(user_den or 0)
                c_n, c_d = int(correct_num or 0), int(correct_den or 0)
                correct = (u_d > 0 and c_d > 0 and u_n == c_n and u_d == c_d)
            except (ValueError, TypeError):
                correct = (user_num == correct_num and user_den == correct_den)
        except Exception:
            correct = False
    elif task.title == 'Общий знаменатель' and task.correct_answer and task.correct_answer.count('|') >= 3:
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            user_parts = [p.strip() for p in (answer or '').split('|')]
            if len(correct_parts) >= 4 and len(user_parts) >= 4:
                try:
                    correct = (
                        int(user_parts[0] or 0) == int(correct_parts[0] or 0)
                        and int(user_parts[1] or 0) == int(correct_parts[1] or 0)
                        and int(user_parts[2] or 0) == int(correct_parts[2] or 0)
                        and int(user_parts[3] or 0) == int(correct_parts[3] or 0)
                    )
                except (ValueError, TypeError):
                    correct = (
                        user_parts[0] == correct_parts[0] and user_parts[1] == correct_parts[1]
                        and user_parts[2] == correct_parts[2] and user_parts[3] == correct_parts[3]
                    )
            else:
                correct = False
        except Exception:
            correct = False
    elif (task.title in ('Сложение и вычитание дробей', 'Умножение и деление дробей', 'Смешанные числа') or
          (task.correct_answer and task.correct_answer.count('|') == 2 and len(task.correct_answer.split('|')) == 3)):
        if not task.correct_answer or task.correct_answer.count('|') < 2:
            correct = _normalize_answer(answer) == _normalize_answer(task.correct_answer)
        else:
            try:
                correct_parts = [p.strip() for p in task.correct_answer.split('|')]
                user_parts = [p.strip() for p in (answer or '').split('|')]
                if len(correct_parts) >= 3:
                    if len(user_parts) == 2:
                        user_parts = ['0', user_parts[0], user_parts[1]]
                    if len(user_parts) >= 3:
                        try:
                            correct = (
                                int(user_parts[0] or 0) == int(correct_parts[0] or 0)
                                and int(user_parts[1] or 0) == int(correct_parts[1] or 0)
                                and int(user_parts[2] or 0) == int(correct_parts[2] or 0)
                            )
                        except (ValueError, TypeError, IndexError):
                            correct = False
                    else:
                        correct = False
                else:
                    correct = _normalize_answer(answer) == _normalize_answer(task.correct_answer)
            except Exception:
                correct = False
    elif task.title == 'Правильные/неправильные дроби' and task.correct_answer and '|' in task.correct_answer:
        try:
            correct_parts = [p.strip() for p in task.correct_answer.split('|')]
            user_parts = [p.strip() for p in (answer or '').split('|')]
            if len(correct_parts) == 3:
                try:
                    correct = (
                        int(user_parts[0] or 0) == int(correct_parts[0] or 0)
                        and int(user_parts[1] or 0) == int(correct_parts[1] or 0)
                        and int(user_parts[2] or 0) == int(correct_parts[2] or 0)
                    )
                except (ValueError, TypeError, IndexError):
                    correct = False
            elif len(correct_parts) == 2:
                if len(user_parts) >= 3:
                    user_num, user_den = user_parts[1], user_parts[2]
                elif len(user_parts) == 2:
                    user_num, user_den = user_parts[0], user_parts[1]
                else:
                    user_num, user_den = '', ''
                try:
                    correct = (
                        int(user_num or 0) == int(correct_parts[0] or 0)
                        and int(user_den or 0) == int(correct_parts[1] or 0)
                        and int(user_den or 0) > 0
                    )
                except (ValueError, TypeError):
                    correct = False
            else:
                correct = False
        except Exception:
            correct = False
    else:
        correct = _answers_equal(answer, task.correct_answer)
    clan_id = current_user.clan_id
    cfg = TerritoryRegionConfig.query.filter_by(region_index=region_index).first()
    if cfg and cfg.is_locked:
        return jsonify({'success': False, 'error': 'Region is locked'}), 400
    state = TerritoryRegionState.query.filter_by(region_index=region_index).first()
    if not state:
        state = TerritoryRegionState(region_index=region_index, owner_class_id=None, owner_clan_id=None, strength=0)
        db.session.add(state)
    # Энергия уже списана при открытии модалки с заданием (api_territory_task)
    # Урон при атаке (чужая/нейтральная область), защита при усилении своей
    is_own_region = (state.owner_clan_id == clan_id)
    base_power = current_user.defense if is_own_region else current_user.damage
    mult = _get_multipliers_for_action(current_user.id, clan_id, region_index, is_attack=not is_own_region)
    power_pct = mult['defense_pct'] if is_own_region else mult['damage_pct']
    power = max(1, int(round(base_power * (1 + power_pct / 100.0))))
    attack_struct_mult, defend_struct_mult = _structure_combat_multipliers_for_region(region_index)
    if is_own_region:
        power = max(1, int(round(power * defend_struct_mult)))
    else:
        power = max(1, int(round(power * attack_struct_mult)))
    if not correct:
        db.session.commit()
        return jsonify({
            'success': True, 'correct': False,
            'owner_clan_id': state.owner_clan_id, 'strength': state.strength,
            'current_energy': current_energy,
            'power': power,
            'is_attack': not is_own_region,
        })
    # Множители опыта и нумов от баффов
    xp_mult = 1 + (mult['xp_reward_pct'] / 100.0)
    nums_mult = 1 + (mult['nums_reward_pct'] / 100.0)
    effective_xp = max(0, int(round(task.xp_reward * xp_mult)))
    # Начисляем опыт
    new_level, leveled_up = current_user.add_experience(effective_xp)
    if leveled_up:
        # При достижении нового уровня энергия восстанавливается до максимума
        current_user.current_energy = current_user.energy
        current_energy = current_user.energy
    # Начисляем Нумы за правильное решение (с разбросом по уровню)
    nums_gained = max(0, int(round(roll_nums_reward(current_user.level) * nums_mult)))
    current_user.nums_balance = (current_user.nums_balance or 0) + nums_gained
    was_neutral = state.owner_clan_id is None
    was_enemy = state.owner_clan_id is not None and state.owner_clan_id != clan_id
    enemy_strength_before = state.strength if was_enemy else 0
    captured_neutral = False
    captured_enemy = False
    if state.owner_clan_id is None:
        state.owner_clan_id = clan_id
        state.strength = min(TERRITORY_MAX_STRENGTH, state.strength + power)
        stats.total_influence_points += power
        captured_neutral = was_neutral
    elif state.owner_clan_id == clan_id:
        state.strength = min(TERRITORY_MAX_STRENGTH, state.strength + power)
        stats.total_influence_points += power
    else:
        state.strength = max(0, state.strength - power)
        stats.total_damage_dealt += power
        if state.strength == 0:
            captured_enemy = enemy_strength_before > 0
            state.owner_clan_id = clan_id
            state.strength = power
            stats.total_influence_points += power
    _consume_one_shot_buffs(current_user.id, clan_id, region_index)
    from achievements import (
        increment_counter, set_counter_max,
        COUNTER_TERRITORY_CORRECT, COUNTER_NEUTRAL_CAPTURES, COUNTER_TERRITORY_CAPTURES,
        COUNTER_NUMS_EARNED, COUNTER_NUMS_BALANCE_MAX,
    )
    increment_counter(current_user.id, COUNTER_TERRITORY_CORRECT)
    if captured_neutral:
        increment_counter(current_user.id, COUNTER_NEUTRAL_CAPTURES)
    if captured_enemy:
        increment_counter(current_user.id, COUNTER_TERRITORY_CAPTURES)
    if nums_gained:
        increment_counter(current_user.id, COUNTER_NUMS_EARNED, nums_gained)
    set_counter_max(current_user.id, COUNTER_NUMS_BALANCE_MAX, current_user.nums_balance or 0)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    xp_needed = current_user.xp_needed_for_next_level
    xp_pct = round((current_user.xp_in_current_level / xp_needed * 100), 1) if xp_needed else 100
    return jsonify({
        'success': True, 'correct': True,
        'owner_clan_id': state.owner_clan_id, 'strength': state.strength,
        'xp_gained': effective_xp, 'level': new_level, 'leveled_up': leveled_up,
        'nums_gained': nums_gained,
        'player_nums_balance': current_user.nums_balance or 0,
        'current_energy': current_energy,
        'player_level': current_user.level,
        'player_xp_in_level': current_user.xp_in_current_level,
        'player_xp_needed': xp_needed,
        'player_xp_pct': xp_pct,
        'player_damage': current_user.damage,
        'player_defense': current_user.defense,
        'newly_unlocked': newly,
        'power': power,
        'is_attack': not is_own_region,
    })


# --- PvP Арена ---
PVP_MIN_LEVEL = 5
PVP_LEVEL_RANGE = 5
PVP_HEALTH_PER_LEVEL = 20
PVP_REWARD_BASE_MULT = 50
PVP_REWARD_SPREAD = 0.3
PVP_DUEL_DURATION_MINUTES = 5

# Вероятности диапазонов цен для PvP-приза
PVP_REWARD_PROB_LOW = 0.7    # до 500 включительно
PVP_REWARD_PROB_MED = 0.2    # 500–1000
PVP_REWARD_PROB_HIGH = 0.08  # 1000–5000
# оставшиеся 0.02 — очень дорогие предметы > 500

# Урон по армии Демогоргонов при верном ответе: шанс того же случайного приза, что в дуэли
DEMOGORGON_DAMAGE_DROP_CHANCE = 0.2

_pvp_last_seen_column_ensured = False
_pvp_wager_columns_ensured = False


def _pvp_ensure_wager_columns():
    """Добавить колонку wager в pvp_duel_challenge и pvp_duel, а также reward_purchase_id в pvp_duel, если их нет."""
    global _pvp_wager_columns_ensured
    if _pvp_wager_columns_ensured:
        return
    try:
        from sqlalchemy import inspect as _inspect
        inspector = _inspect(db.engine)
        tables = inspector.get_table_names()
        for table in ('pvp_duel_challenge', 'pvp_duel'):
            if table not in tables:
                continue
            columns = [col['name'] for col in inspector.get_columns(table)]
            if 'wager' not in columns:
                with db.engine.begin() as c2:
                    c2.execute(text(f"ALTER TABLE {table} ADD COLUMN wager INTEGER DEFAULT 0 NOT NULL"))
        # reward_purchase_id только в pvp_duel
        if 'pvp_duel' in tables:
            columns = [col['name'] for col in inspector.get_columns('pvp_duel')]
            if 'reward_purchase_id' not in columns:
                with db.engine.begin() as c2:
                    c2.execute(text("ALTER TABLE pvp_duel ADD COLUMN reward_purchase_id INTEGER"))
    except Exception:
        pass
    _pvp_wager_columns_ensured = True


def _pvp_arena_ensure_last_seen_column():
    """При первом обращении к арене: добавить колонку last_seen_at в pvp_arena_presence, если её нет (без отдельной миграции)."""
    global _pvp_last_seen_column_ensured
    if _pvp_last_seen_column_ensured:
        return
    try:
        from sqlalchemy import inspect as _inspect
        inspector = _inspect(db.engine)
        if 'pvp_arena_presence' not in inspector.get_table_names():
            _pvp_last_seen_column_ensured = True
            return
        columns = [col['name'] for col in inspector.get_columns('pvp_arena_presence')]
        if 'last_seen_at' in columns:
            _pvp_last_seen_column_ensured = True
            return
        _dt = 'TIMESTAMP' if db.engine.dialect.name == 'postgresql' else 'DATETIME'
        with db.engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE pvp_arena_presence ADD COLUMN last_seen_at {_dt}"))
            conn.execute(text("UPDATE pvp_arena_presence SET last_seen_at = entered_at"))
    except Exception:
        pass
    _pvp_last_seen_column_ensured = True


def _pvp_arena_cleanup_stale():
    """Удалить присутствия на арене, у которых last_seen_at старше PVP_ARENA_INACTIVITY_MINUTES или не задан."""
    _pvp_arena_ensure_last_seen_column()
    limit = datetime.now() - timedelta(minutes=PVP_ARENA_INACTIVITY_MINUTES)
    stale = PvPArenaPresence.query.filter(
        db.or_(PvPArenaPresence.last_seen_at.is_(None), PvPArenaPresence.last_seen_at < limit)
    ).all()
    for p in stale:
        db.session.delete(p)
    if stale:
        db.session.commit()


def _pvp_arena_touch_presence():
    """Обновить last_seen_at у текущего пользователя на арене. Возвращает presence или None."""
    presence = PvPArenaPresence.query.filter_by(user_id=current_user.id).first()
    if presence:
        presence.last_seen_at = datetime.now()
        db.session.commit()
    return presence


def _pvp_arena_presence_valid(presence):
    """Проверить, что присутствие ещё «активно» (не просрочено по last_seen_at)."""
    if not presence or not getattr(presence, 'last_seen_at', None):
        return True
    limit = datetime.now() - timedelta(minutes=PVP_ARENA_INACTIVITY_MINUTES)
    return presence.last_seen_at >= limit


@app.route('/pvp-arena')
@login_required
def pvp_arena_page():
    """Страница PvP арены: кнопка входа (5+ ур.), после входа — список участников и чат."""
    level = current_user.level or 1
    can_enter = level >= PVP_MIN_LEVEL
    _pvp_ensure_wager_columns()
    _pvp_arena_cleanup_stale()
    presence = PvPArenaPresence.query.filter_by(user_id=current_user.id).first()
    on_arena = presence is not None and _pvp_arena_presence_valid(presence)
    if presence and not on_arena:
        db.session.delete(presence)
        db.session.commit()
        on_arena = False
    # Если пользователь в активной дуэли — перенаправить на страницу дуэли
    active_duel = PvPDuel.query.filter(
        db.or_(
            PvPDuel.challenger_id == current_user.id,
            PvPDuel.defender_id == current_user.id
        ),
        PvPDuel.status == 'active'
    ).first()
    if active_duel:
        return redirect(url_for('pvp_duel_page', duel_id=active_duel.id))
    avatar_url = url_for('static', filename=_avatar_static_filename(current_user.avatar_filename)) if getattr(current_user, 'avatar_filename', None) else None
    return render_template(
        'pvp_arena.html',
        can_enter=can_enter,
        on_arena=on_arena,
        pvp_min_level=PVP_MIN_LEVEL,
        avatar_url=avatar_url,
    )


@app.route('/api/pvp/enter', methods=['POST'])
@login_required
def api_pvp_enter():
    if (current_user.level or 1) < PVP_MIN_LEVEL:
        return jsonify({'success': False, 'error': f'Вход на арену доступен с {PVP_MIN_LEVEL} уровня'}), 403
    _pvp_arena_cleanup_stale()
    presence = PvPArenaPresence.query.filter_by(user_id=current_user.id).first()
    first_visit = False
    if not presence:
        presence = PvPArenaPresence(user_id=current_user.id)
        db.session.add(presence)
        first_visit = True
    else:
        presence.last_seen_at = datetime.now()
    from achievements import increment_counter, COUNTER_PVP_ARENA_VISITS
    if first_visit:
        increment_counter(current_user.id, COUNTER_PVP_ARENA_VISITS)
    newly = _check_achievements(current_user.id)
    db.session.commit()
    return jsonify({'success': True, 'newly_unlocked': newly})


@app.route('/api/pvp/leave', methods=['POST'])
@login_required
def api_pvp_leave():
    PvPArenaPresence.query.filter_by(user_id=current_user.id).delete()
    PvPDuelChallenge.query.filter(
        db.or_(
            PvPDuelChallenge.challenger_id == current_user.id,
            PvPDuelChallenge.defender_id == current_user.id,
        ),
        PvPDuelChallenge.status == 'pending',
    ).delete(synchronize_session=False)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/pvp/participants')
@login_required
def api_pvp_participants():
    """Список всех пользователей на арене. can_challenge — можно ли вызвать (диапазон уровней ±PVP_LEVEL_RANGE)."""
    _pvp_arena_touch_presence()
    _pvp_arena_cleanup_stale()
    presences = PvPArenaPresence.query.all()
    my_level = current_user.level or 1
    low, high = my_level - PVP_LEVEL_RANGE, my_level + PVP_LEVEL_RANGE
    participants = []
    for p in presences:
        if p.user_id == current_user.id:
            continue
        u = User.query.get(p.user_id)
        if not u:
            continue
        lvl = u.level or 1
        can_challenge = low <= lvl <= high
        avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if getattr(u, 'avatar_filename', None) else None
        participants.append({
            'id': u.id,
            'username': u.username,
            'character_name': u.character_name or u.username,
            'level': lvl,
            'damage': u.damage,
            'defense': u.defense,
            'avatar_url': avatar_url,
            'can_challenge': can_challenge,
        })
    return jsonify({'success': True, 'participants': participants})


@app.route('/api/pvp/chat', methods=['GET'])
@login_required
def api_pvp_chat_get():
    """Сообщения чата арены. Без before_id — последние limit сообщений (по умолчанию 20). С before_id — более старые сообщения (для подгрузки при скролле)."""
    presence = _pvp_arena_touch_presence()
    if not presence:
        return jsonify({'success': False, 'error': 'Вы не на арене'}), 403
    limit = min(100, request.args.get('limit', 20, type=int))
    before_id = request.args.get('before_id', type=int)
    if before_id is not None:
        messages = PvPArenaChatMessage.query.filter(PvPArenaChatMessage.id < before_id).order_by(PvPArenaChatMessage.id.desc()).limit(limit).all()
        messages = list(reversed(messages))
        has_more = len(messages) == limit
    else:
        messages = PvPArenaChatMessage.query.order_by(PvPArenaChatMessage.id.desc()).limit(limit).all()
        messages = list(reversed(messages))
        min_id = min((m.id for m in messages), default=None)
        has_more = PvPArenaChatMessage.query.filter(PvPArenaChatMessage.id < min_id).first() is not None if min_id is not None else False
    out = []
    for m in messages:
        u = User.query.get(m.user_id)
        name = (u.character_name or u.username) if u else '?'
        avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if u and getattr(u, 'avatar_filename', None) else None
        out.append({
            'id': m.id,
            'user_id': m.user_id,
            'user_name': name,
            'avatar_url': avatar_url,
            'text': filter_chat_text(m.text),
            'created_at': m.created_at.isoformat() if m.created_at else None,
        })
    return jsonify({'success': True, 'messages': out, 'has_more': has_more})


@app.route('/api/pvp/chat', methods=['POST'])
@login_required
def api_pvp_chat_post():
    presence = _pvp_arena_touch_presence()
    if not presence:
        return jsonify({'success': False, 'error': 'Вы не на арене'}), 403
    data = request.get_json() or {}
    text = (data.get('text') or '').strip()
    if not text or len(text) > 2000:
        return jsonify({'success': False, 'error': 'Сообщение пустое или слишком длинное'}), 400
    text = filter_chat_text(text)
    msg = PvPArenaChatMessage(user_id=current_user.id, text=text)
    db.session.add(msg)
    db.session.commit()
    return jsonify({'success': True, 'id': msg.id})


def _pvp_max_wager_for_challenge(challenger_balance, defender_balance):
    """Максимальная ставка при вызове: не больше 20% от баланса каждого из участников."""
    max_ch = max(0, int((challenger_balance or 0) * 20 / 100))
    max_def = max(0, int((defender_balance or 0) * 20 / 100))
    return min(max_ch, max_def)


@app.route('/api/pvp/max-wager')
@login_required
def api_pvp_max_wager():
    """Максимальная допустимая ставка при вызове указанного игрока (min из 20% баланса вызывающего и 20% вызываемого). Баланс соперника не раскрывается."""
    _pvp_ensure_wager_columns()
    presence = _pvp_arena_touch_presence()
    if not presence:
        return jsonify({'success': False, 'error': 'Вы не на арене'}), 403
    defender_id = request.args.get('defender_id', type=int)
    if not defender_id:
        return jsonify({'success': False, 'error': 'Укажите defender_id'}), 400
    defender = User.query.get(defender_id)
    if not defender or defender.id == current_user.id:
        return jsonify({'success': False, 'error': 'Соперник не найден'}), 404
    _pvp_arena_cleanup_stale()
    def_presence = PvPArenaPresence.query.filter_by(user_id=defender.id).first()
    if not def_presence or not _pvp_arena_presence_valid(def_presence):
        return jsonify({'success': False, 'error': 'Соперник не на арене'}), 400
    my_level = current_user.level or 1
    def_level = defender.level or 1
    if abs(my_level - def_level) > PVP_LEVEL_RANGE:
        return jsonify({'success': False, 'error': 'Вне диапазона уровней'}), 400
    max_wager = _pvp_max_wager_for_challenge(current_user.nums_balance or 0, defender.nums_balance or 0)
    return jsonify({'success': True, 'max_wager': max_wager})


@app.route('/api/pvp/challenge', methods=['POST'])
@login_required
def api_pvp_challenge():
    """Вызвать на дуэль (проверка уровня ±5). Ставка: от 1 до min(20% баланса вызывающего, 20% баланса вызываемого)."""
    _pvp_ensure_wager_columns()
    presence = _pvp_arena_touch_presence()
    if not presence:
        return jsonify({'success': False, 'error': 'Вы не на арене'}), 403
    data = request.get_json() or {}
    defender_id = data.get('defender_id')
    wager = data.get('wager')
    if not defender_id:
        return jsonify({'success': False, 'error': 'Укажите соперника'}), 400
    try:
        wager = int(wager) if wager is not None else 0
    except (TypeError, ValueError):
        wager = 0
    defender = User.query.get(defender_id)
    if not defender:
        return jsonify({'success': False, 'error': 'Соперник не найден'}), 404
    if defender.id == current_user.id:
        return jsonify({'success': False, 'error': 'Нельзя вызвать самого себя'}), 400
    _pvp_arena_cleanup_stale()
    def_presence = PvPArenaPresence.query.filter_by(user_id=defender.id).first()
    if not def_presence or not _pvp_arena_presence_valid(def_presence):
        return jsonify({'success': False, 'error': 'Соперник не на арене'}), 400
    my_level = current_user.level or 1
    def_level = defender.level or 1
    if abs(my_level - def_level) > PVP_LEVEL_RANGE:
        return jsonify({'success': False, 'error': f'Можно вызывать только игроков с уровнем в диапазоне ±{PVP_LEVEL_RANGE}'}), 400
    max_wager = _pvp_max_wager_for_challenge(current_user.nums_balance or 0, defender.nums_balance or 0)
    if wager <= 0:
        return jsonify({'success': False, 'error': 'Ставка должна быть больше нуля'}), 400
    if wager > max_wager:
        return jsonify({'success': False, 'error': f'Максимальная ставка для этого вызова: {max_wager} нумов'}), 400
    # Проверить, нет ли уже ожидающего вызова от меня к этому игроку
    existing = PvPDuelChallenge.query.filter_by(
        challenger_id=current_user.id, defender_id=defender.id, status='pending'
    ).first()
    if existing:
        return jsonify({'success': False, 'error': 'Вы уже отправили вызов этому игроку'}), 400
    challenge = PvPDuelChallenge(challenger_id=current_user.id, defender_id=defender.id, status='pending', wager=wager)
    db.session.add(challenge)
    db.session.commit()
    return jsonify({'success': True, 'challenge_id': challenge.id})


@app.route('/api/pvp/challenges')
@login_required
def api_pvp_challenges():
    """Входящие вызовы на дуэль (для отображения кнопки «Принять»)."""
    _pvp_arena_touch_presence()
    _pvp_arena_cleanup_stale()
    incoming = PvPDuelChallenge.query.filter_by(defender_id=current_user.id, status='pending').order_by(PvPDuelChallenge.created_at.desc()).all()
    out = []
    for c in incoming:
        u = c.challenger
        if not u:
            continue
        avatar_url = url_for('static', filename=_avatar_static_filename(u.avatar_filename)) if getattr(u, 'avatar_filename', None) else None
        wager = getattr(c, 'wager', 0) or 0
        out.append({
            'id': c.id,
            'challenger_id': u.id,
            'challenger_name': u.character_name or u.username,
            'challenger_level': u.level or 1,
            'avatar_url': avatar_url,
            'wager': wager,
        })
    return jsonify({'success': True, 'challenges': out})


@app.route('/api/pvp/accept-challenge', methods=['POST'])
@login_required
def api_pvp_accept_challenge():
    _pvp_ensure_wager_columns()
    data = request.get_json() or {}
    challenge_id = data.get('challenge_id')
    if not challenge_id:
        return jsonify({'success': False, 'error': 'challenge_id обязателен'}), 400
    challenge = PvPDuelChallenge.query.get(challenge_id)
    if not challenge or challenge.defender_id != current_user.id or challenge.status != 'pending':
        return jsonify({'success': False, 'error': 'Вызов не найден или уже обработан'}), 404
    wager = getattr(challenge, 'wager', 0) or 0
    if wager > 0:
        bal_ch = challenge.challenger.nums_balance or 0
        bal_de = challenge.defender.nums_balance or 0
        if bal_ch < wager:
            return jsonify({'success': False, 'error': 'У инициатора вызова недостаточно нумов для ставки'}), 400
        if bal_de < wager:
            return jsonify({'success': False, 'error': 'У вас недостаточно нумов для ставки (нужно {} нумов)'.format(wager)}), 400
        challenge.challenger.nums_balance = bal_ch - wager
        challenge.defender.nums_balance = bal_de - wager
    challenge.status = 'accepted'
    db.session.commit()
    # Создать дуэль
    ch = challenge.challenger
    de = challenge.defender
    max_hp_ch = _pvp_max_health(ch)
    max_hp_de = _pvp_max_health(de)
    duel = PvPDuel(
        challenger_id=ch.id,
        defender_id=de.id,
        challenger_health=max_hp_ch,
        defender_health=max_hp_de,
        challenger_max_health=max_hp_ch,
        defender_max_health=max_hp_de,
        current_turn_user_id=ch.id,
        status='active',
        wager=wager,
    )
    db.session.add(duel)
    db.session.commit()
    return jsonify({'success': True, 'duel_id': duel.id})


@app.route('/api/pvp/my-active-duel')
@login_required
def api_pvp_my_active_duel():
    """Есть ли у текущего пользователя активная дуэль (чтобы перенаправить инициатора вызова на страницу боя)."""
    _pvp_arena_touch_presence()
    duel = PvPDuel.query.filter(
        db.or_(
            PvPDuel.challenger_id == current_user.id,
            PvPDuel.defender_id == current_user.id
        ),
        PvPDuel.status == 'active'
    ).first()
    return jsonify({'success': True, 'duel_id': duel.id if duel else None})


@app.route('/api/pvp/decline-challenge', methods=['POST'])
@login_required
def api_pvp_decline_challenge():
    data = request.get_json() or {}
    challenge_id = data.get('challenge_id')
    if not challenge_id:
        return jsonify({'success': False, 'error': 'challenge_id обязателен'}), 400
    challenge = PvPDuelChallenge.query.get(challenge_id)
    if not challenge or challenge.defender_id != current_user.id or challenge.status != 'pending':
        return jsonify({'success': False, 'error': 'Вызов не найден или уже обработан'}), 404
    challenge.status = 'declined'
    db.session.commit()
    return jsonify({'success': True})


def _pvp_duel_apply_stake_result(duel):
    """После завершения дуэли: выдать награду по ставке. Победитель получает 2*wager, при ничьей — обоим возврат по wager."""
    wager = getattr(duel, 'wager', 0) or 0
    if wager <= 0:
        return
    if duel.winner_id:
        winner = duel.winner
        if winner:
            winner.nums_balance = (winner.nums_balance or 0) + 2 * wager
    else:
        # Ничья — возврат ставки обоим
        for u in (duel.challenger, duel.defender):
            if u:
                u.nums_balance = (u.nums_balance or 0) + wager


def _pvp_choose_random_reward_item():
    """
    Выбрать случайный предмет для приза победителю дуэли.
    Используются товары территории (усиления, проклятия, снаряжение) с разными диапазонами цен.
    """
    base_query = ShopItem.query.filter(
        ShopItem.shop_context == SHOP_CONTEXT_TERRITORY,
        ShopItem.category.in_([SHOP_CATEGORY_ENHANCEMENT, SHOP_CATEGORY_CURSE, SHOP_CATEGORY_EQUIPMENT])
    )

    r = random.random()
    if r < PVP_REWARD_PROB_LOW:
        # До 500 включительно
        price_filter = ShopItem.price <= 500
    elif r < PVP_REWARD_PROB_LOW + PVP_REWARD_PROB_MED:
        # 500–1000 включительно (строго >500 до 1000)
        price_filter = db.and_(ShopItem.price > 500, ShopItem.price <= 1000)
    elif r < PVP_REWARD_PROB_LOW + PVP_REWARD_PROB_MED + PVP_REWARD_PROB_HIGH:
        # 1000–5000 включительно
        price_filter = db.and_(ShopItem.price > 1000, ShopItem.price <= 5000)
    else:
        # Очень дорогие: >5000
        price_filter = ShopItem.price > 5000

    items = base_query.filter(price_filter).all()
    if not items:
        # Фоллбэк: любые подходящие товары территории
        items = base_query.all()
        if not items:
            return None
    return random.choice(items)


def _award_pvp_style_random_shop_item_to_user(user):
    """
    Случайный предмет лавки территории (та же выборка и веса цен, что приз за победу в дуэли).
    Возвращает UserShopPurchase или None.
    """
    if not user:
        return None
    item = _pvp_choose_random_reward_item()
    if not item:
        return None
    purchase = UserShopPurchase(user_id=user.id, shop_item_id=item.id)
    db.session.add(purchase)
    db.session.flush()
    return purchase


def _pvp_duel_award_random_item(duel):
    """
    Начислить победителю дуэли случайный предмет (UserShopPurchase).
    Вызывается только если есть победитель.
    """
    if not duel or not duel.winner_id:
        return None
    winner = duel.winner
    if not winner:
        return None
    purchase = _award_pvp_style_random_shop_item_to_user(winner)
    if not purchase:
        return None
    try:
        duel.reward_purchase_id = purchase.id
    except Exception:
        # Даже если что-то пошло не так при сохранении ссылки, награду всё равно выдаём
        pass
    try:
        si = purchase.shop_item
        logger.info("PvP duel %s: winner %s awarded item %s (price=%s)", duel.id, winner.id, si.id, si.price)
    except Exception:
        # Логирование не должно ломать транзакцию
        pass
    return purchase


def _pvp_duel_check_time_limit(duel):
    """Если дуэль активна и время вышло (5 мин) — завершить по оставшемуся здоровью. Победитель тот, у кого больше HP; при равенстве — ничья."""
    if duel.status != 'active' or not duel.created_at:
        return
    end_time = duel.created_at + timedelta(minutes=PVP_DUEL_DURATION_MINUTES)
    if datetime.now() <= end_time:
        return
    if duel.challenger_health > duel.defender_health:
        duel.winner_id = duel.challenger_id
    elif duel.defender_health > duel.challenger_health:
        duel.winner_id = duel.defender_id
    else:
        duel.winner_id = None
    duel.status = 'finished'
    duel.finished_at = datetime.now()
    if duel.winner_id:
        _pvp_duel_award_random_item(duel)
    _pvp_duel_apply_stake_result(duel)
    db.session.commit()


def _pvp_duel_damage(attacker, defender):
    """Урон в дуэли: max(5, атака атакующего − защита соперника * 0.2) + бонусы умений."""
    atk = attacker.damage
    ab = _get_ability_bonuses(attacker.id)
    pvp_pct = float(ab.get('pvp_damage_pct', 0) or 0)
    pvp_add = int(ab.get('pvp_damage_add', 0) or 0)
    atk = int(round(atk * (1 + pvp_pct / 100.0))) + pvp_add
    defense = defender.defense * 0.2
    dmg = max(5, int(round(atk - defense)))
    return dmg


def _pvp_max_health(user):
    """Макс. HP в дуэли: база от уровня, процент умений, затем плоская прибавка."""
    base = PVP_HEALTH_PER_LEVEL * (user.level or 1)
    ab = _get_ability_bonuses(user.id)
    pct = float(ab.get('pvp_hp_pct', 0) or 0)
    return int(round(base * (1 + pct / 100.0))) + int(ab.get('pvp_hp_add', 0) or 0)


@app.route('/pvp-duel/<int:duel_id>')
@login_required
def pvp_duel_page(duel_id):
    duel = PvPDuel.query.get(duel_id)
    if not duel:
        flash('Дуэль не найдена.', 'error')
        return redirect(url_for('pvp_arena_page'))
    if current_user.id not in (duel.challenger_id, duel.defender_id):
        flash('Вы не участник этой дуэли.', 'error')
        return redirect(url_for('pvp_arena_page'))
    if duel.status == 'finished':
        duel_wager = getattr(duel, 'wager', 0) or 0
        reward_item = None
        reward_item_image_url = None
        reward_purchase = None
        if duel.winner_id and getattr(duel, 'reward_purchase_id', None):
            reward_purchase = UserShopPurchase.query.get(duel.reward_purchase_id)
        if reward_purchase and reward_purchase.shop_item:
            reward_item = reward_purchase.shop_item
            if reward_item.image_filename:
                reward_item_image_url = url_for('static', filename=_avatar_static_filename(reward_item.image_filename))
        return render_template(
            'pvp_duel.html',
            duel_id=duel_id,
            duel=duel,
            finished=True,
            winner=duel.winner,
            duel_wager=duel_wager,
            reward_item=reward_item,
            reward_item_image_url=reward_item_image_url,
        )
    opponent = duel.defender if current_user.id == duel.challenger_id else duel.challenger
    me_is_challenger = current_user.id == duel.challenger_id
    my_health = duel.challenger_health if me_is_challenger else duel.defender_health
    my_max = duel.challenger_max_health if me_is_challenger else duel.defender_max_health
    opp_health = duel.defender_health if me_is_challenger else duel.challenger_health
    opp_max = duel.defender_max_health if me_is_challenger else duel.challenger_max_health
    my_turn = duel.current_turn_user_id == current_user.id
    opp_avatar = url_for('static', filename=_avatar_static_filename(opponent.avatar_filename)) if getattr(opponent, 'avatar_filename', None) else None
    my_avatar = url_for('static', filename=_avatar_static_filename(current_user.avatar_filename)) if getattr(current_user, 'avatar_filename', None) else None
    opp_buffs = get_active_buffs_for_display(user_id=opponent.id)
    my_buffs = get_active_buffs_for_display(user_id=current_user.id)
    duel_ends_at = duel.created_at + timedelta(minutes=PVP_DUEL_DURATION_MINUTES) if duel.created_at else None
    # Передаём время окончания в UTC с суффиксом Z, чтобы JS не интерпретировал как локальное
    duel_ends_at_iso = (duel_ends_at.isoformat() + 'Z') if duel_ends_at else None
    return render_template(
        'pvp_duel.html',
        duel_id=duel_id,
        duel=duel,
        finished=False,
        opponent=opponent,
        my_health=my_health,
        my_max_health=my_max,
        opp_health=opp_health,
        opp_max_health=opp_max,
        my_turn=my_turn,
        opp_avatar_url=opp_avatar,
        my_avatar_url=my_avatar,
        opp_buffs=opp_buffs,
        my_buffs=my_buffs,
        duel_ends_at_iso=duel_ends_at_iso,
        duel_duration_minutes=PVP_DUEL_DURATION_MINUTES,
    )


@app.route('/api/pvp/duel/<int:duel_id>/state')
@login_required
def api_pvp_duel_state(duel_id):
    duel = PvPDuel.query.get(duel_id)
    if not duel or current_user.id not in (duel.challenger_id, duel.defender_id):
        return jsonify({'success': False, 'error': 'Дуэль не найдена'}), 404
    _pvp_duel_check_time_limit(duel)
    me_is_challenger = current_user.id == duel.challenger_id
    end_time = duel.created_at + timedelta(minutes=PVP_DUEL_DURATION_MINUTES) if duel.created_at else None
    duel_ends_at_iso = (end_time.isoformat() + 'Z') if end_time else None
    return jsonify({
        'success': True,
        'status': duel.status,
        'challenger_health': duel.challenger_health,
        'defender_health': duel.defender_health,
        'challenger_max_health': duel.challenger_max_health,
        'defender_max_health': duel.defender_max_health,
        'winner_id': duel.winner_id,
        'my_health': duel.challenger_health if me_is_challenger else duel.defender_health,
        'my_max_health': duel.challenger_max_health if me_is_challenger else duel.defender_max_health,
        'opp_health': duel.defender_health if me_is_challenger else duel.challenger_health,
        'opp_max_health': duel.defender_max_health if me_is_challenger else duel.challenger_max_health,
        'duel_ends_at_iso': duel_ends_at_iso,
    })


def _pvp_random_task(difficulty):
    """Случайная задача для дуэли: случайный генератор или из БД."""
    if TERRITORY_GENERATOR_BY_NAME:
        name = random.choice(list(TERRITORY_GENERATOR_BY_NAME.keys()))
        gen_fn = TERRITORY_GENERATOR_BY_NAME[name]
        if gen_fn:
            try:
                t = gen_fn(difficulty)
                if t:
                    task = TerritoryTask(
                        title=t.get('title', 'Задача'),
                        text=t.get('description', ''),
                        correct_answer=t.get('correct_answer', ''),
                        xp_reward=t.get('points', 20),
                    )
                    db.session.add(task)
                    db.session.flush()
                    d = task.to_dict_public()
                    if t.get('answer_type'):
                        d['answer_type'] = t['answer_type']
                    if t.get('display_frac1'):
                        d['display_frac1'] = t['display_frac1']
                    if t.get('display_frac2'):
                        d['display_frac2'] = t['display_frac2']
                    if t.get('display_frac'):
                        d['display_frac'] = t['display_frac']
                    if t.get('display_operator') is not None:
                        d['display_operator'] = t['display_operator']
                    if 'int_part_zero' in t:
                        d['int_part_zero'] = t['int_part_zero']
                    if t.get('multi_frac_expression'):
                        d['multi_frac_expression'] = True
                    if t.get('answer_hint'):
                        d['answer_hint'] = t['answer_hint']
                    if t.get('display_kind'):
                        d['display_kind'] = t['display_kind']
                    return task, d
            except Exception as e:
                logger.exception('PvP task gen error: %s', e)
    task = TerritoryTask.query.order_by(db.func.random()).first()
    if not task:
        return None, None
    return task, task.to_dict_public()


@app.route('/api/pvp/duel/<int:duel_id>/task')
@login_required
def api_pvp_duel_task(duel_id):
    duel = PvPDuel.query.get(duel_id)
    if not duel or current_user.id not in (duel.challenger_id, duel.defender_id):
        return jsonify({'success': False, 'error': 'Дуэль не найдена'}), 404
    _pvp_duel_check_time_limit(duel)
    if duel.status != 'active':
        return jsonify({'success': False, 'error': 'Дуэль завершена'}), 400
    avg_level = ((duel.challenger.level or 1) + (duel.defender.level or 1)) // 2
    difficulty = _territory_difficulty_from_level(max(1, avg_level))
    task, task_dict = _pvp_random_task(difficulty)
    if not task or not task_dict:
        return jsonify({'success': False, 'error': 'Нет доступных задач'}), 404
    db.session.commit()
    return jsonify({'success': True, 'task': task_dict, 'task_id': task.id})


@app.route('/api/pvp/duel/<int:duel_id>/answer', methods=['POST'])
@login_required
def api_pvp_duel_answer(duel_id):
    duel = PvPDuel.query.get(duel_id)
    if not duel or current_user.id not in (duel.challenger_id, duel.defender_id):
        return jsonify({'success': False, 'error': 'Дуэль не найдена'}), 404
    _pvp_duel_check_time_limit(duel)
    if duel.status != 'active':
        return jsonify({'success': False, 'error': 'Дуэль завершена'}), 400
    data = request.get_json() or {}
    task_id = data.get('task_id')
    answer = data.get('answer')
    if task_id is None:
        return jsonify({'success': False, 'error': 'task_id обязателен'}), 400
    task = TerritoryTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': 'Задача не найдена'}), 404
    correct = _check_task_answer(task, answer)
    attacker = current_user
    defender = duel.defender if current_user.id == duel.challenger_id else duel.challenger
    dmg = _pvp_duel_damage(attacker, defender) if correct else 0
    if correct:
        if current_user.id == duel.challenger_id:
            duel.defender_health = max(0, duel.defender_health - dmg)
        else:
            duel.challenger_health = max(0, duel.challenger_health - dmg)
        if duel.challenger_health <= 0 or duel.defender_health <= 0:
            duel.status = 'finished'
            # При равенстве здоровья (в т.ч. оба 0) — ничья
            if duel.challenger_health <= 0 and duel.defender_health <= 0:
                duel.winner_id = None
            else:
                duel.winner_id = attacker.id
            duel.finished_at = datetime.now()
            if duel.winner_id:
                _pvp_duel_award_random_item(duel)
            _pvp_duel_apply_stake_result(duel)
    newly_me = []
    if duel.status == 'finished':
        for uid in (duel.challenger_id, duel.defender_id):
            u_new = _check_achievements(uid)
            if uid == current_user.id:
                newly_me = u_new
    db.session.commit()
    me_is_challenger = current_user.id == duel.challenger_id
    return jsonify({
        'success': True,
        'correct': correct,
        'damage': dmg,
        'status': duel.status,
        'winner_id': duel.winner_id,
        'challenger_health': duel.challenger_health,
        'defender_health': duel.defender_health,
        'challenger_max_health': duel.challenger_max_health,
        'defender_max_health': duel.defender_max_health,
        'my_health': duel.challenger_health if me_is_challenger else duel.defender_health,
        'my_max_health': duel.challenger_max_health if me_is_challenger else duel.defender_max_health,
        'opp_health': duel.defender_health if me_is_challenger else duel.challenger_health,
        'opp_max_health': duel.defender_max_health if me_is_challenger else duel.challenger_max_health,
        'newly_unlocked': newly_me,
    })


# Штраф за сдачу в дуэли: -5% опыта (с возможным понижением уровня), -1 к атаке и защите
PVP_SURRENDER_XP_PENALTY_PERCENT = 5
PVP_SURRENDER_SKILL_PENALTY = 1


def _apply_surrender_penalty(user):
    """Применить штраф за сдачу: -5% опыта (пересчёт уровня), -1 к атаке и защите."""
    # −5% опыта
    exp = user.experience or 0
    penalty_xp = max(0, int(exp * PVP_SURRENDER_XP_PENALTY_PERCENT / 100))
    user.experience = max(0, exp - penalty_xp)
    user.level = level_from_experience(user.experience)
    # −1 к атаке и защите (не ниже 0)
    user.damage_skill = max(0, (user.damage_skill or 0) - PVP_SURRENDER_SKILL_PENALTY)
    user.defense_skill = max(0, (user.defense_skill or 0) - PVP_SURRENDER_SKILL_PENALTY)


@app.route('/api/pvp/duel/<int:duel_id>/surrender', methods=['POST'])
@login_required
def api_pvp_duel_surrender(duel_id):
    """Сдаться и выйти из дуэли. Игрок проигрывает, победителем становится соперник. За сдачу — штраф."""
    duel = PvPDuel.query.get(duel_id)
    if not duel or current_user.id not in (duel.challenger_id, duel.defender_id):
        return jsonify({'success': False, 'error': 'Дуэль не найдена'}), 404
    if duel.status != 'active':
        return jsonify({'success': False, 'error': 'Дуэль уже завершена'}), 400
    winner = duel.defender if current_user.id == duel.challenger_id else duel.challenger
    loser = current_user
    _apply_surrender_penalty(loser)
    duel.status = 'finished'
    duel.winner_id = winner.id
    duel.finished_at = datetime.now()
    _pvp_duel_award_random_item(duel)
    _pvp_duel_apply_stake_result(duel)
    newly_me = []
    for uid in (duel.challenger_id, duel.defender_id):
        u_new = _check_achievements(uid)
        if uid == current_user.id:
            newly_me = u_new
    db.session.commit()
    return jsonify({'success': True, 'newly_unlocked': newly_me})


# Тестовая страница для просмотра анимации сундука (без логики рейда/дропа)
@app.route('/chest-test')
def chest_test_page():
    return render_template('chest_test.html')

# API для получения случайной доступной задачи босса
@app.route('/api/raid-boss/task', methods=['GET'])
def get_random_boss_task():
    from sqlalchemy import func
    active_boss = Boss.query.filter_by(is_active=True).first()
    if not active_boss:
        return jsonify({'success': False, 'error': 'Нет активного босса'}), 404
    
    # Получаем задачи, которые ещё не решены, ОДНИМ запросом (без N+1)
    solved_exists = db.session.query(BossTaskSolution.id).filter(
        BossTaskSolution.task_id == BossTask.id,
        BossTaskSolution.is_correct == True
    ).exists()
    available_query = (
        BossTask.query
        .filter(BossTask.boss_id == active_boss.id)
        .filter(~solved_exists)
        .order_by(BossTask.id.asc())
    )
    
    total_available = available_query.count()
    if total_available <= 0:
        return jsonify({
            'success': True, 
            'boss_defeated': True,
            'message': 'Босс побежден! Все задачи решены.'
        })
    
    # Выбираем случайную задачу (без загрузки всех задач в память)
    offset = random.randrange(total_available)
    random_task = available_query.offset(offset).limit(1).first()
    if not random_task:
        # Редкий случай гонки/изменений: считаем, что задач больше нет
        return jsonify({
            'success': True,
            'boss_defeated': True,
            'message': 'Босс побежден! Все задачи решены.'
        })

    return jsonify({
        'success': True,
        # Мы гарантировали, что задача не решена, поэтому не делаем лишний запрос в to_dict()
        'task': random_task.to_dict(is_solved_override=False),
        'boss_defeated': False
    })

# API для сохранения имени пользователя
@app.route('/api/raid-boss/save-user', methods=['POST'])
def save_boss_user():
    try:
        data = request.json
        if not data:
            return jsonify({'success': False, 'error': 'Данные не получены'}), 400
        
        name = data.get('name', '').strip()
        user_id = data.get('user_id', None)  # текущий ID пользователя (если меняем имя)
        
        # Валидация имени
        is_valid, error_message = validate_user_name(name)
        if not is_valid:
            logger.warning(f"Попытка сохранить невалидное имя: {name}")
            return jsonify({'success': False, 'error': error_message}), 400

        # Если user_id передан и валиден — обновляем имя у этого же пользователя (ID НЕ меняем).
        if user_id is not None and str(user_id).strip() != '':
            is_uid_valid, user_obj, uid_error = validate_user_id(user_id)
            if is_uid_valid and user_obj:
                user_obj.name = name
                db.session.commit()
                logger.info(f"Обновлено имя пользователя: user_id={user_obj.id}, name={name}")
                return jsonify({
                    'success': True,
                    'user_id': user_obj.id,
                    'user_name': user_obj.name
                })

            logger.warning(f"Передан невалидный user_id для смены имени: {user_id} ({uid_error}). Создаю нового пользователя.")

        # Иначе создаем нового пользователя (имя НЕ уникально)
        try:
            new_user = BossUser(name=name)
            db.session.add(new_user)
            db.session.commit()
            logger.info(f"Создан новый пользователь: user_id={new_user.id}, name={name}")
            return jsonify({
                'success': True,
                'user_id': new_user.id,
                'user_name': new_user.name
            })
        except Exception as e:
            db.session.rollback()
            logger.error(f"Неожиданная ошибка при создании пользователя: {e}")
            return jsonify({'success': False, 'error': 'Ошибка при создании пользователя'}), 500
            
    except Exception as e:
        logger.error(f"Критическая ошибка в save_boss_user: {e}")
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# API для отправки ответа на задачу босса
@app.route('/api/raid-boss/submit', methods=['POST'])
def submit_boss_task_answer():
    try:
        data = request.json
        if not data:
            return jsonify({'success': False, 'error': 'Данные не получены'}), 400
        
        task_id = data.get('task_id')
        class_id = data.get('class_id')
        user_name = data.get('user_name', '').strip()
        user_id = data.get('user_id')  # ID пользователя из куки
        answer = data.get('answer', '').strip()
        
        # Валидация обязательных полей
        if not task_id or not class_id or not answer:
            return jsonify({'success': False, 'error': 'Все поля обязательны'}), 400
        
        # Валидация и проверка user_id на сервере
        validated_user = None
        if user_id:
            is_valid, validated_user, error = validate_user_id(user_id)
            if not is_valid:
                logger.warning(f"Невалидный user_id: {user_id}, ошибка: {error}")
                # Не блокируем отправку ответа, но не обрабатываем дроп
                user_id = None
            else:
                # Используем валидированное имя пользователя
                if validated_user and not user_name:
                    user_name = validated_user.name
        
        # Если имя пользователя не указано, используем название класса
        if not user_name:
            class_obj = Class.query.get(class_id)
            if class_obj:
                user_name = class_obj.name
            else:
                user_name = 'Аноним'
        
        # Получаем задачу и босса
        try:
            task = db.get_or_404(BossTask, task_id)
        except Exception:
            return jsonify({'success': False, 'error': 'Задача не найдена'}), 404
        
        active_boss = Boss.query.filter_by(is_active=True, id=task.boss_id).first()
        
        if not active_boss:
            return jsonify({'success': False, 'error': 'Босс не активен'}), 404
        
        # Проверяем, не решена ли задача уже
        if task.is_solved():
            return jsonify({'success': False, 'error': 'Задача уже решена'}), 400
        
        # Проверяем правильность ответа
        is_correct = task.correct_answer.strip().lower() == answer.strip().lower()

        # Записываем в БД ТОЛЬКО правильные решения
        if not is_correct:
            return jsonify({
                'success': True,
                'correct': False,
                'message': 'Неверный ответ. Попробуйте еще раз!',
                'update_progress': True,
                'is_correct': False
            })

        # Сохраняем правильное решение (уникальный partial индекс защищает от race condition)
        try:
            solution = BossTaskSolution(
                boss_id=active_boss.id,
                task_id=task.id,
                class_id=class_id,
                user_name=user_name,
                user_id=validated_user.id if validated_user else None,
                answer=answer,
                is_correct=True
            )
            db.session.add(solution)
            db.session.commit()
            logger.info(
                f"Правильный ответ сохранен: task_id={task_id}, "
                f"user_id={validated_user.id if validated_user else None}"
            )
        except IntegrityError:
            # Кто-то успел записать правильный ответ параллельно
            db.session.rollback()
            return jsonify({'success': False, 'error': 'Задача уже решена другим пользователем'}), 400
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка при сохранении правильного ответа: {e}")
            return jsonify({'success': False, 'error': 'Ошибка при сохранении ответа'}), 500

        # Обрабатываем дроп только если user_id валиден
        try:
            drop_reward = None
            if validated_user:
                drop_reward, drop_error = process_drop_reward(
                    active_boss.id,
                    validated_user.id,
                    task.id,
                    class_id=class_id
                )
                if drop_error:
                    logger.warning(f"Ошибка при обработке дропа: {drop_error}")

            response_data = {
                'success': True,
                'correct': True,
                'message': f'Правильно! Вы нанесли {task.points} урона боссу!',
                'update_progress': True,
                'is_correct': True
            }

            if drop_reward:
                response_data['drop_reward'] = {
                    'drop_name': drop_reward.drop.name if drop_reward.drop else '',
                    'drop_id': drop_reward.drop_id,
                    # вероятность/редкость дропа для UI (high/medium/very_low)
                    'probability': drop_reward.drop.probability if drop_reward.drop else None
                }

            return jsonify(response_data)
        except Exception as e:
            logger.error(f"Ошибка при обработке дропа/ответа: {e}")
            return jsonify({
                'success': True,
                'correct': True,
                'message': f'Правильно! Вы нанесли {task.points} урона боссу!',
                'update_progress': True,
                'is_correct': True
            })
            
    except Exception as e:
        logger.error(f"Критическая ошибка в submit_boss_task_answer: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# API для получения статистики босса
@app.route('/api/raid-boss/stats')
def get_boss_stats():
    # Получаем boss_id из параметров запроса, если есть
    boss_id = request.args.get('boss_id', type=int)
    
    if boss_id:
        boss = Boss.query.get(boss_id)
    else:
        # Если не указан, ищем активного, иначе последнего
        boss = Boss.query.filter_by(is_active=True).first()
        if not boss:
            boss = Boss.query.order_by(Boss.created_at.desc()).first()
    
    if not boss:
        return jsonify({'success': False, 'error': 'Нет босса'}), 404
    
    # Получаем все классы
    classes = Class.query.all()
    class_damage = {}
    
    for class_obj in classes:
        damage = db.session.query(db.func.sum(BossTask.points)).join(
            BossTaskSolution, BossTaskSolution.task_id == BossTask.id
        ).filter(
            BossTaskSolution.boss_id == boss.id,
            BossTaskSolution.class_id == class_obj.id,
            BossTaskSolution.is_correct == True
        ).scalar() or 0
        class_damage[class_obj.id] = {
            'class_name': class_obj.name,
            'damage': damage
        }
    
    total_health = boss.get_total_health()
    current_health = boss.get_current_health(total_health=total_health)
    
    return jsonify({
        'success': True,
        'boss': {
            'id': boss.id,
            'name': boss.name,
            'total_health': total_health,
            'current_health': current_health,
            'is_active': boss.is_active
        },
        'class_damage': class_damage
    })


# Публичное API: топ игроков по классу для страницы рейд-босса
# Важно: отдаём данные ТОЛЬКО после победы босса (HP=0), чтобы не подсвечивать результаты во время рейда.
@app.route('/api/raid-boss/top-users-by-class', methods=['GET'])
def raid_boss_top_users_by_class():
    # boss_id можно передать явно; иначе используем активного, либо последнего созданного
    boss_id = request.args.get('boss_id', type=int)
    limit = request.args.get('limit', default=10, type=int)
    class_id = request.args.get('class_id', type=int)

    if limit is None or limit <= 0:
        limit = 10
    # страхуем от слишком больших значений
    limit = min(int(limit), 50)

    if boss_id:
        boss = Boss.query.get(boss_id)
    else:
        boss = Boss.query.filter_by(is_active=True).first()
        if not boss:
            boss = Boss.query.order_by(Boss.created_at.desc()).first()

    if not boss:
        return jsonify({'success': False, 'error': 'Нет босса'}), 404

    total_health = boss.get_total_health()
    current_health = boss.get_current_health(total_health=total_health)
    if current_health > 0:
        return jsonify({'success': False, 'error': 'Босс ещё не побеждён'}), 403

    # Для публичной страницы рейда склеиваем одинаковые имена (без учёта регистра)
    _, top_by_class = _get_boss_top_players_by_class_merged_names_data(boss_id=boss.id, limit=limit)

    if class_id is not None:
        class_id_int = int(class_id)
        cls_block = next((x for x in top_by_class if int(x.get('class_id')) == class_id_int), None)
        if not cls_block:
            # если данных нет — возвращаем пустой список (класс мог существовать, но без участников)
            class_obj = Class.query.get(class_id_int)
            return jsonify({
                'success': True,
                'boss': boss.to_dict(),
                'class_id': class_id_int,
                'class_name': class_obj.name if class_obj else None,
                'users': []
            })
        return jsonify({
            'success': True,
            'boss': boss.to_dict(),
            'class_id': int(cls_block.get('class_id')),
            'class_name': cls_block.get('class_name'),
            'users': cls_block.get('users', [])
        })

    return jsonify({
        'success': True,
        'boss': boss.to_dict(),
        'top_by_class': top_by_class
    })

# API для управления дропами босса
@app.route('/api/bosses/<int:boss_id>/drops', methods=['GET'])
@admin_required
def get_boss_drops(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    drops = BossDrop.query.filter_by(boss_id=boss_id).all()
    return jsonify({'success': True, 'drops': [drop.to_dict() for drop in drops]})

@app.route('/api/bosses/<int:boss_id>/drops', methods=['POST'])
@admin_required
def create_boss_drop(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    data = request.json
    name = data.get('name', '').strip()
    probability = data.get('probability', 'medium')
    max_per_user_raw = data.get('max_per_user', None)
    
    if not name:
        return jsonify({'success': False, 'error': 'Название дропа обязательно'}), 400
    
    if probability not in ['high', 'medium', 'very_low']:
        return jsonify({'success': False, 'error': 'Неверная вероятность'}), 400

    max_per_user = None
    if max_per_user_raw is not None and str(max_per_user_raw).strip() != '':
        try:
            max_per_user = int(max_per_user_raw)
        except (ValueError, TypeError):
            return jsonify({'success': False, 'error': 'Неверный формат max_per_user'}), 400
        if max_per_user <= 0:
            max_per_user = None  # 0/отрицательное = без ограничений
    
    new_drop = BossDrop(
        boss_id=boss_id,
        name=name,
        probability=probability,
        max_per_user=max_per_user
    )
    db.session.add(new_drop)
    db.session.commit()
    
    return jsonify({'success': True, 'drop': new_drop.to_dict()})

@app.route('/api/bosses/<int:boss_id>/drops/<int:drop_id>', methods=['PUT'])
@admin_required
def update_boss_drop(boss_id, drop_id):
    boss = db.get_or_404(Boss, boss_id)
    drop = db.get_or_404(BossDrop, drop_id)
    
    if drop.boss_id != boss_id:
        return jsonify({'success': False, 'error': 'Дроп не принадлежит этому боссу'}), 400
    
    data = request.json
    if 'name' in data:
        drop.name = data['name'].strip()
    if 'probability' in data:
        if data['probability'] not in ['high', 'medium', 'very_low']:
            return jsonify({'success': False, 'error': 'Неверная вероятность'}), 400
        drop.probability = data['probability']
    if 'max_per_user' in data:
        raw = data.get('max_per_user', None)
        if raw is None or str(raw).strip() == '':
            drop.max_per_user = None
        else:
            try:
                value = int(raw)
            except (ValueError, TypeError):
                return jsonify({'success': False, 'error': 'Неверный формат max_per_user'}), 400
            drop.max_per_user = None if value <= 0 else value
    
    db.session.commit()
    return jsonify({'success': True, 'drop': drop.to_dict()})

@app.route('/api/bosses/<int:boss_id>/drops/<int:drop_id>', methods=['DELETE'])
@admin_required
def delete_boss_drop(boss_id, drop_id):
    boss = db.get_or_404(Boss, boss_id)
    drop = db.get_or_404(BossDrop, drop_id)
    
    if drop.boss_id != boss_id:
        return jsonify({'success': False, 'error': 'Дроп не принадлежит этому боссу'}), 400
    
    db.session.delete(drop)
    db.session.commit()
    return jsonify({'success': True})

# API для получения списка пользователей босса
@app.route('/api/bosses/<int:boss_id>/users', methods=['GET'])
@admin_required
def get_boss_users(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    # Получаем всех пользователей, которые решали задачи этого босса
    users = db.session.query(BossUser).join(
        BossTaskSolution, BossTaskSolution.user_id == BossUser.id
    ).filter(
        BossTaskSolution.boss_id == boss_id
    ).distinct().all()
    
    return jsonify({'success': True, 'users': [user.to_dict() for user in users]})


def _get_boss_top_users_by_class_data(boss_id: int, limit: int = 10):
    """
    Возвращает (boss, top_by_class) для boss_id.

    top_by_class: список объектов:
      {class_id, class_name, users: [{user_id, user_name, solved_correct, last_correct_at, position}]}

    Правила:
    - "Основной" класс пользователя выбирается по большинству его правильных решений.
      Тай-брейк: более поздний solved_at, затем меньший class_id.
    - Число решенных задач для рейтинга = количество правильных решений пользователя В ЕГО ОСНОВНОМ КЛАССЕ.
      (Это устраняет ситуацию, когда пользователь попадает в топ класса за счёт решений другим классом.)
    - Ранжирование внутри класса: solved_correct desc, last_correct_at desc, user_id asc.
    """
    from sqlalchemy import func

    boss = db.get_or_404(Boss, boss_id)

    # Считаем, сколько правильных решений каждый пользователь отправил за каждый класс
    class_counts = db.session.query(
        BossTaskSolution.user_id.label('user_id'),
        BossTaskSolution.class_id.label('class_id'),
        func.count(BossTaskSolution.id).label('cnt'),
        func.max(BossTaskSolution.solved_at).label('last_at')
    ).filter(
        BossTaskSolution.boss_id == boss_id,
        BossTaskSolution.is_correct == True,
        BossTaskSolution.user_id.isnot(None)
    ).group_by(
        BossTaskSolution.user_id,
        BossTaskSolution.class_id
    ).subquery()

    # Ранжируем классы внутри каждого пользователя, чтобы выбрать "основной"
    main_class_ranked = db.session.query(
        class_counts.c.user_id.label('user_id'),
        class_counts.c.class_id.label('main_class_id'),
        func.row_number().over(
            partition_by=class_counts.c.user_id,
            order_by=(
                class_counts.c.cnt.desc(),
                class_counts.c.last_at.desc(),
                class_counts.c.class_id.asc()
            )
        ).label('rn')
    ).subquery()

    main_class = db.session.query(
        main_class_ranked.c.user_id,
        main_class_ranked.c.main_class_id
    ).filter(
        main_class_ranked.c.rn == 1
    ).subquery()

    # Для рейтинга берём счётчик/последнюю дату ИМЕННО по основному классу
    main_class_stats = db.session.query(
        class_counts.c.user_id.label('user_id'),
        class_counts.c.class_id.label('class_id'),
        class_counts.c.cnt.label('solved_correct'),
        class_counts.c.last_at.label('last_correct_at')
    ).subquery()

    ranked = db.session.query(
        main_class.c.main_class_id.label('class_id'),
        Class.name.label('class_name'),
        BossUser.id.label('user_id'),
        BossUser.name.label('user_name'),
        main_class_stats.c.solved_correct.label('solved_correct'),
        main_class_stats.c.last_correct_at.label('last_correct_at'),
        func.row_number().over(
            partition_by=main_class.c.main_class_id,
            order_by=(
                main_class_stats.c.solved_correct.desc(),
                main_class_stats.c.last_correct_at.desc(),
                BossUser.id.asc()
            )
        ).label('pos')
    ).join(
        BossUser, BossUser.id == main_class.c.user_id
    ).join(
        Class, Class.id == main_class.c.main_class_id
    ).join(
        main_class_stats,
        db.and_(
            main_class_stats.c.user_id == main_class.c.user_id,
            main_class_stats.c.class_id == main_class.c.main_class_id
        )
    ).subquery()

    rows = db.session.query(
        ranked.c.class_id,
        ranked.c.class_name,
        ranked.c.user_id,
        ranked.c.user_name,
        ranked.c.solved_correct,
        ranked.c.last_correct_at,
        ranked.c.pos
    ).filter(
        ranked.c.pos <= int(limit)
    ).order_by(
        ranked.c.class_name.asc(),
        ranked.c.pos.asc()
    ).all()

    by_class: dict[int, dict] = {}
    for r in rows:
        class_id = int(r.class_id)
        if class_id not in by_class:
            by_class[class_id] = {
                'class_id': class_id,
                'class_name': r.class_name,
                'users': []
            }
        by_class[class_id]['users'].append({
            'user_id': int(r.user_id),
            'user_name': r.user_name,
            'solved_correct': int(r.solved_correct or 0),
            'last_correct_at': r.last_correct_at.isoformat() if r.last_correct_at else None,
            'position': int(r.pos)
        })

    return boss, list(by_class.values())


def _get_boss_top_players_by_class_merged_names_data(boss_id: int, limit: int = 10):
    """
    Версия топа по классам, которая объединяет пользователей с одинаковыми именами
    (без учёта регистра) и суммирует число правильных решений.

    Возвращает (boss, top_by_class), где top_by_class:
      {class_id, class_name, users: [{user_id, user_name, solved_correct, last_correct_at, position}]}

    Примечание:
    - В этом режиме один "пользователь" может соответствовать нескольким BossUser.id.
      Для стабильности отдаём user_id = минимальный BossUser.id среди объединённых.
    """
    import re
    from sqlalchemy import func

    boss = db.get_or_404(Boss, boss_id)

    def canonical_name_key(raw: str) -> str:
        """
        Делает ключ, одинаковый для:
          - разного регистра
          - лишних пробелов/пунктуации
          - перестановки слов (например, "иванов иван" == "иван иванов")
        """
        s = (raw or '').strip().lower()
        if not s:
            return ''
        s = s.replace('ё', 'е')
        # всё, что не буква/цифра — в пробел
        s = re.sub(r'[^0-9a-zа-я]+', ' ', s, flags=re.IGNORECASE)
        parts = [p for p in s.split() if p]
        if not parts:
            return ''
        parts.sort()
        return ' '.join(parts)

    # База: считаем по "сырому" ключу (lower(trim(name))) и классу, затем уже склеиваем в Python
    raw_key_expr = func.lower(func.trim(BossUser.name))
    base_rows = db.session.query(
        raw_key_expr.label('raw_key'),
        BossTaskSolution.class_id.label('class_id'),
        func.count(BossTaskSolution.id).label('cnt'),
        func.max(BossTaskSolution.solved_at).label('last_at'),
        func.min(BossUser.id).label('min_user_id'),
        func.min(BossUser.name).label('any_name')
    ).join(
        BossUser, BossUser.id == BossTaskSolution.user_id
    ).filter(
        BossTaskSolution.boss_id == boss_id,
        BossTaskSolution.is_correct == True,
        BossTaskSolution.user_id.isnot(None),
        BossUser.name.isnot(None),
        func.length(func.trim(BossUser.name)) > 0
    ).group_by(
        raw_key_expr,
        BossTaskSolution.class_id
    ).all()

    # 1) Склеиваем варианты имён в один ключ + суммируем по классу
    per_name_class: dict[tuple[str, int], dict] = {}
    # для отображения имени: выберем вариант с наибольшим суммарным cnt (тай-брейк: last_at)
    display_choice: dict[str, dict] = {}

    for r in base_rows:
        raw_key = str(r.raw_key or '').strip()
        canon = canonical_name_key(raw_key)
        if not canon:
            continue
        class_id = int(r.class_id)
        cnt = int(r.cnt or 0)
        last_at = r.last_at
        min_user_id = int(r.min_user_id) if r.min_user_id is not None else None
        any_name = r.any_name

        k = (canon, class_id)
        agg = per_name_class.get(k)
        if not agg:
            per_name_class[k] = {
                'canon': canon,
                'class_id': class_id,
                'cnt': cnt,
                'last_at': last_at,
                'min_user_id': min_user_id,
            }
        else:
            agg['cnt'] += cnt
            if last_at and (agg['last_at'] is None or last_at > agg['last_at']):
                agg['last_at'] = last_at
            if min_user_id is not None:
                if agg['min_user_id'] is None or min_user_id < agg['min_user_id']:
                    agg['min_user_id'] = min_user_id

        dc = display_choice.get(canon)
        score = (cnt, last_at or 0)
        if not dc or score > dc['score']:
            display_choice[canon] = {
                'score': score,
                'name': any_name or raw_key
            }

    # 2) Для каждого канонического имени выбираем "основной" класс
    per_name: dict[str, dict] = {}
    for (canon, class_id), st in per_name_class.items():
        cur = per_name.get(canon)
        cand = (st['cnt'], st['last_at'] or 0, -class_id)  # -class_id чтобы меньший class_id был "больше" при сравнении
        if not cur or cand > cur['best']:
            per_name[canon] = {
                'best': cand,
                'main_class_id': class_id,
                'solved_correct': st['cnt'],
                'last_correct_at': st['last_at'],
                'min_user_id': st['min_user_id'],
            }

    # 3) Группируем по основному классу и ранжируем
    class_names = {c.id: c.name for c in Class.query.all()}
    by_class_users: dict[int, list] = {}
    for canon, info in per_name.items():
        class_id = int(info['main_class_id'])
        by_class_users.setdefault(class_id, []).append({
            'canon': canon,
            'user_id': info['min_user_id'],
            'user_name': (display_choice.get(canon) or {}).get('name') or canon,
            'solved_correct': int(info['solved_correct'] or 0),
            'last_correct_at': info['last_correct_at'],
        })

    top_by_class: list[dict] = []
    for class_id, users in by_class_users.items():
        users.sort(key=lambda u: (
            -int(u['solved_correct'] or 0),
            -(u['last_correct_at'].timestamp() if u['last_correct_at'] else 0),
            u['canon']
        ))
        users = users[: int(limit)]
        out_users = []
        for idx, u in enumerate(users, start=1):
            out_users.append({
                'user_id': u['user_id'],
                'user_name': u['user_name'],
                'solved_correct': int(u['solved_correct'] or 0),
                'last_correct_at': u['last_correct_at'].isoformat() if u['last_correct_at'] else None,
                'position': idx
            })
        top_by_class.append({
            'class_id': int(class_id),
            'class_name': class_names.get(class_id),
            'users': out_users
        })

    top_by_class.sort(key=lambda x: (x.get('class_name') or ''))
    return boss, top_by_class


# API: топ-10 пользователей по каждому классу (класс определяется по большинству отправленных решений)
@app.route('/api/bosses/<int:boss_id>/top-users-by-class', methods=['GET'])
@admin_required
def get_boss_top_users_by_class(boss_id):
    boss, top_by_class = _get_boss_top_users_by_class_data(boss_id=boss_id, limit=10)
    return jsonify({
        'success': True,
        'boss': boss.to_dict(),
        'top_by_class': top_by_class
    })


# Админ-страница: топ-10 по классам (таблица)
@app.route('/admin/bosses/<int:boss_id>/top-users-by-class', methods=['GET'])
@admin_required
def admin_boss_top_users_by_class(boss_id):
    boss, top_by_class = _get_boss_top_users_by_class_data(boss_id=boss_id, limit=10)
    return render_template(
        'admin/boss_top_users_by_class.html',
        boss=boss,
        boss_dict=boss.to_dict(),
        top_by_class=top_by_class
    )

# API для получения списка выпавших дропов
@app.route('/api/bosses/<int:boss_id>/drop-rewards', methods=['GET'])
@admin_required
def get_boss_drop_rewards(boss_id):
    boss = db.get_or_404(Boss, boss_id)
    rewards = BossDropReward.query.filter_by(boss_id=boss_id).order_by(
        BossDropReward.received_at.desc()
    ).all()
    
    # Для старых записей (до добавления class_id/task_id) пробуем аккуратно восстановить класс
    # по последнему правильному ответу пользователя по этому боссу.
    response_rewards = []
    for reward in rewards:
        data = reward.to_dict()
        if not data.get('class_id'):
            inferred_solution = BossTaskSolution.query.filter_by(
                boss_id=boss_id,
                user_id=reward.user_id,
                is_correct=True
            ).order_by(BossTaskSolution.solved_at.desc()).first()
            if inferred_solution:
                data['class_id'] = inferred_solution.class_id
                inferred_class = Class.query.get(inferred_solution.class_id)
                data['class_name'] = inferred_class.name if inferred_class else None
        response_rewards.append(data)

    return jsonify({'success': True, 'rewards': response_rewards})

# Обработчик завершения приложения для остановки планировщика
@app.teardown_appcontext
def shutdown_scheduler(exception):
    pass  # Планировщик будет работать в фоне


def _pid_alive(pid):
    if os.name == 'nt':
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _territory_bot_pids():
    """Уже запущенные territory_bots.py — чтобы клан не играл в двух копиях."""
    pids = []

    def add(pid):
        try:
            pid = int(pid)
        except (TypeError, ValueError):
            return
        if pid != os.getpid() and pid not in pids and _pid_alive(pid):
            pids.append(pid)

    pid_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'territory_bots.pid')
    try:
        with open(pid_path, encoding='utf-8') as fh:
            text = fh.read().strip()
        if text.isdigit():
            add(text)
    except OSError:
        pass

    if os.name != 'nt':
        try:
            for name in os.listdir('/proc'):
                if not name.isdigit():
                    continue
                try:
                    with open(f'/proc/{name}/cmdline', 'rb') as fh:
                        cmd = fh.read().replace(b'\x00', b' ').decode('utf-8', 'replace')
                except OSError:
                    continue
                if 'territory_bots.py' in cmd:
                    add(name)
        except OSError:
            pass
        return pids

    import subprocess
    try:
        out = subprocess.check_output(
            [
                'powershell', '-NoProfile', '-Command',
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                "Where-Object { $_.CommandLine -match 'territory_bots\\.py' } | "
                "ForEach-Object { $_.ProcessId }",
            ],
            text=True,
            errors='replace',
            timeout=20,
        )
    except Exception:
        return []
    for line in out.splitlines():
        if line.strip().isdigit():
            add(line.strip())
    return pids


def _stop_territory_bots(proc=None):
    import signal
    import time
    pids = set(_territory_bot_pids())
    if proc is not None and proc.poll() is None:
        pids.add(proc.pid)
    for pid in pids:
        if pid == os.getpid():
            continue
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.time() + 8
    while time.time() < deadline and any(_pid_alive(pid) for pid in pids):
        time.sleep(0.2)
    pid_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'territory_bots.pid')
    try:
        os.remove(pid_path)
    except OSError:
        pass


def _start_territory_bots(require_reloader=True):
    """Клан играет, пока живёт процесс, который слушает сайт.

    debug-релоадер сначала поднимает родителя, потом дочерний процесс.
    При запуске через python app.py боты нужны только в дочернем
    (WERKZEUG_RUN_MAIN): иначе после перезагрузки кода останется вторая копия клана.
    Под gunicorn экземпляр один — тот, кто держит лок планировщика.
    VALERA_SKIP_BOTS=1 — запустить сайт без ботов.
    """
    if os.environ.get('VALERA_SKIP_BOTS') == '1':
        return None
    if require_reloader and os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        return None
    import subprocess
    import sys
    _stop_territory_bots()
    root = os.path.dirname(os.path.abspath(__file__))
    script = os.path.join(root, 'territory_bots.py')
    env = os.environ.copy()
    env['VALERA_SKIP_SCHEDULER'] = '1'
    env['PYTHONUNBUFFERED'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    proc = subprocess.Popen([sys.executable, '-u', script], cwd=root, env=env)
    try:
        with open(os.path.join(root, 'territory_bots.pid'), 'w', encoding='utf-8') as fh:
            fh.write(str(proc.pid))
    except OSError:
        pass
    message = f'Боты четырёх кланов запущены, pid {proc.pid}. Ходы пишутся в app.log.'
    print(message)
    logger.info(message)
    return proc


if __name__ == '__main__':
    with app.app_context():
        ensure_database_tables()
    bots = _start_territory_bots()
    try:
        app.run(debug=True)
    finally:
        _stop_territory_bots(bots)
        # Останавливаем планировщик при завершении приложения
        if scheduler.running:
            scheduler.shutdown()
