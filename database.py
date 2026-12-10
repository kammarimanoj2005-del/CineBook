import json
import logging
import os
import re
import sqlite3
import tempfile
import threading
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Set, Tuple


DATA_DIR = os.path.dirname(os.path.abspath(__file__))
MOVIES_FILE = os.path.join(DATA_DIR, "movies.json")
BOOKINGS_FILE = os.path.join(DATA_DIR, "bookings.json")
DB_FILE = os.path.join(DATA_DIR, "movie_booking.db")
DEFAULT_THEATRE = "PVR: Nexus Mall (Audi 1)"
DEFAULT_SHOWTIMES = "10:30 AM, 02:15 PM, 06:45 PM, 09:30 PM"

_SEAT_PATTERN = re.compile(r"^[A-E][1-8]$")
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_PATTERN = re.compile(r"^[+\d][\d\s().-]{5,19}$")
_MIGRATION_NAME = "legacy_json_bookings_import_v1"
_INITIALIZED_PATHS = set()
_INITIALIZED_LEGACY_PATHS = set()
_INITIALIZATION_LOCK = threading.RLock()
_LOGGER = logging.getLogger(__name__)


class BookingError(Exception):
    """Base exception for booking and storage operations."""


class InvalidBookingError(BookingError):
    """Raised when booking input does not satisfy the booking rules."""


class SeatUnavailableError(BookingError):
    """Raised when one or more requested seats are already reserved."""


class BookingNotFoundError(BookingError):
    """Raised when the requested booking ID does not exist."""


class BookingAlreadyCancelledError(BookingError):
    """Raised when a cancelled booking is cancelled again."""


class BookingIdConflictError(BookingError):
    """Raised when a booking ID is already in use."""


class DataStoreError(BookingError):
    """Raised when booking data cannot be read or safely persisted."""


def _database_path(db_path: Optional[str] = None) -> str:
    return os.path.abspath(os.fspath(db_path or DB_FILE))


def _connect(db_path: Optional[str] = None) -> sqlite3.Connection:
    connection = sqlite3.connect(_database_path(db_path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def _normalized_show_part(value: str) -> str:
    return str(value).strip().casefold()


def _normalized_status(value: object) -> str:
    status = str(value or "CONFIRMED").strip().casefold()
    if status in ("confirmed", "booked"):
        return "CONFIRMED"
    if status in ("cancelled", "canceled"):
        return "CANCELLED"
    raise DataStoreError("A booking has an unsupported status; no records were changed.")


def _parse_seats(value: object) -> List[str]:
    if isinstance(value, str):
        seats = [seat.strip().upper() for seat in value.split(",") if seat.strip()]
    elif isinstance(value, (list, tuple, set)):
        seats = [str(seat).strip().upper() for seat in value if str(seat).strip()]
    else:
        raise InvalidBookingError("Seats must be provided as a list or comma-separated string.")
    if not seats:
        raise InvalidBookingError("Choose at least one seat.")
    if len(seats) != len(set(seats)):
        raise InvalidBookingError("A seat cannot be selected more than once.")
    invalid = [seat for seat in seats if not _SEAT_PATTERN.fullmatch(seat)]
    if invalid:
        raise InvalidBookingError("Seat codes must be from A1 through E8.")
    return sorted(seats)


def _booking_from_row(row: sqlite3.Row) -> Dict[str, object]:
    seats = [seat.strip().upper() for seat in str(row["seats"] or "").split(",") if seat.strip()]
    return {
        "id": row["id"],
        "booking_id": row["booking_id"],
        "customer_name": row["customer_name"],
        "customer_phone": row["customer_phone"] or "",
        "customer_email": row["customer_email"] or "",
        "movie": row["movie_title"],
        "theatre": row["theatre"] or DEFAULT_THEATRE,
        "show_date": row["show_date"] or "",
        "showtime": row["show_time"] or "",
        "seats": seats,
        "ticket_count": row["seat_count"],
        "total_price": row["total_amount"],
        "timestamp": row["booking_timestamp"] or "",
        "status": _normalized_status(row["status"]),
        "cancellation_timestamp": row["cancellation_timestamp"] or "",
    }


def _create_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS movies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            genre TEXT NOT NULL,
            duration TEXT NOT NULL,
            price INTEGER NOT NULL,
            rating TEXT DEFAULT '8.5/10',
            description TEXT,
            showtimes TEXT DEFAULT '10:30 AM, 02:15 PM, 06:45 PM, 09:30 PM',
            poster_emoji TEXT DEFAULT '🎬'
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id TEXT NOT NULL UNIQUE,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL DEFAULT '',
            customer_email TEXT,
            movie_id INTEGER,
            movie_title TEXT NOT NULL,
            show_date TEXT NOT NULL DEFAULT '',
            show_time TEXT NOT NULL DEFAULT '',
            seats TEXT NOT NULL,
            seat_count INTEGER NOT NULL,
            total_amount INTEGER NOT NULL,
            booking_timestamp TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'CONFIRMED',
            theatre TEXT NOT NULL DEFAULT 'PVR: Nexus Mall (Audi 1)',
            cancellation_timestamp TEXT,
            FOREIGN KEY (movie_id) REFERENCES movies(id)
        )
        """
    )

    booking_columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(bookings)")
    }
    if "theatre" not in booking_columns:
        connection.execute(
            "ALTER TABLE bookings ADD COLUMN theatre TEXT NOT NULL "
            "DEFAULT 'PVR: Nexus Mall (Audi 1)'"
        )
    if "cancellation_timestamp" not in booking_columns:
        connection.execute(
            "ALTER TABLE bookings ADD COLUMN cancellation_timestamp TEXT"
        )

    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_bookings_booking_id_ci "
        "ON bookings(UPPER(booking_id))"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            name TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )
    _ensure_show_seats_schema(connection)
    connection.execute(
        """
        UPDATE bookings
        SET status = CASE
            WHEN LOWER(TRIM(status)) IN ('cancelled', 'canceled') THEN 'CANCELLED'
            WHEN LOWER(TRIM(status)) IN ('confirmed', 'booked') THEN 'CONFIRMED'
            ELSE status
        END
        """
    )


def _ensure_show_seats_schema(connection: sqlite3.Connection) -> None:
    table_exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'show_seats'"
    ).fetchone()
    if not table_exists:
        _create_show_seats_table(connection)
        return

    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(show_seats)")
    }
    expected_unique_columns = (
        "movie_title",
        "theatre",
        "show_date",
        "show_time",
        "seat_id",
    )
    unique_column_sets = []
    for index in connection.execute("PRAGMA index_list(show_seats)"):
        if index["unique"]:
            unique_column_sets.append(
                tuple(
                    row["name"]
                    for row in connection.execute(
                        "PRAGMA index_info({})".format(json.dumps(index["name"]))
                    )
                )
            )
    has_target_unique_index = expected_unique_columns in unique_column_sets
    if "theatre" in columns and has_target_unique_index:
        return

    old_rows = connection.execute("SELECT * FROM show_seats").fetchall()
    connection.execute("ALTER TABLE show_seats RENAME TO show_seats_legacy")
    _create_show_seats_table(connection)
    old_columns = {row["name"] for row in connection.execute(
        "PRAGMA table_info(show_seats_legacy)"
    )}
    for row in old_rows:
        theatre = row["theatre"] if "theatre" in old_columns else DEFAULT_THEATRE
        connection.execute(
            """
            INSERT INTO show_seats
                (id, movie_title, theatre, show_date, show_time, seat_id, booking_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["id"],
                _normalized_show_part(row["movie_title"]),
                _normalized_show_part(theatre),
                _normalized_show_part(row["show_date"]),
                _normalized_show_part(row["show_time"]),
                str(row["seat_id"]).strip().upper(),
                row["booking_id"],
            ),
        )
    connection.execute("DROP TABLE show_seats_legacy")


def _create_show_seats_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE show_seats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            movie_title TEXT NOT NULL,
            theatre TEXT NOT NULL,
            show_date TEXT NOT NULL,
            show_time TEXT NOT NULL,
            seat_id TEXT NOT NULL,
            booking_id TEXT NOT NULL,
            UNIQUE(movie_title, theatre, show_date, show_time, seat_id),
            FOREIGN KEY (booking_id) REFERENCES bookings(booking_id) ON DELETE CASCADE
        )
        """
    )


def _legacy_booking_data(path: str) -> List[dict]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        _LOGGER.exception("Could not read the legacy booking file.")
        raise DataStoreError(
            "The legacy booking file could not be read; it was left unchanged."
        ) from exc
    if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
        raise DataStoreError(
            "The legacy booking file has an invalid structure; it was left unchanged."
        )
    return data


def _movie_id_for_title(connection: sqlite3.Connection, title: str) -> Optional[int]:
    row = connection.execute(
        "SELECT id FROM movies WHERE LOWER(TRIM(title)) = LOWER(TRIM(?)) LIMIT 1",
        (title,),
    ).fetchone()
    return row["id"] if row else None


def _legacy_booking_values(
    connection: sqlite3.Connection, booking: dict
) -> Tuple[object, ...]:
    booking_id = str(booking.get("booking_id", "")).strip()
    customer_name = str(booking.get("customer_name", "")).strip()
    movie_title = str(booking.get("movie") or booking.get("movie_title") or "").strip()
    show_date = str(booking.get("show_date") or booking.get("date") or "").strip()
    show_time = str(booking.get("showtime") or booking.get("show_time") or "").strip()
    theatre = str(booking.get("theatre") or DEFAULT_THEATRE).strip()
    if not booking_id or not customer_name or not movie_title:
        raise DataStoreError(
            "A legacy booking is missing its ID, customer name, or movie title."
        )

    seats = _parse_seats(booking.get("seats"))
    status = _normalized_status(booking.get("status", "CONFIRMED"))
    raw_amount = booking.get("total_price", booking.get("total_amount", 0))
    try:
        amount_value = float(raw_amount)
        if amount_value < 0 or not amount_value.is_integer():
            raise ValueError("Amount must be a non-negative whole number.")
        total_amount = int(amount_value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise DataStoreError("A legacy booking has an invalid total amount.") from exc

    movie_id = _movie_id_for_title(connection, movie_title)
    return (
        booking_id,
        customer_name,
        str(booking.get("customer_phone") or "").strip(),
        str(booking.get("customer_email") or "").strip().lower(),
        movie_id,
        movie_title,
        show_date,
        show_time,
        ", ".join(seats),
        len(seats),
        total_amount,
        str(booking.get("timestamp") or booking.get("booking_timestamp") or "").strip(),
        status,
        theatre,
        str(booking.get("cancellation_timestamp") or "").strip() or None,
    )


def _import_legacy_bookings(
    connection: sqlite3.Connection, legacy_bookings_path: Optional[str]
) -> None:
    if not legacy_bookings_path:
        return
    if connection.execute(
        "SELECT 1 FROM schema_migrations WHERE name = ?", (_MIGRATION_NAME,)
    ).fetchone():
        return

    records = _legacy_booking_data(legacy_bookings_path)
    for booking in records:
        values = _legacy_booking_values(connection, booking)
        existing = connection.execute(
            "SELECT booking_id FROM bookings WHERE UPPER(booking_id) = UPPER(?)",
            (values[0],),
        ).fetchone()
        if existing:
            raise DataStoreError(
                "A booking ID exists in both stores; migration stopped without "
                "discarding either record."
            )
        connection.execute(
            """
            INSERT INTO bookings (
                booking_id, customer_name, customer_phone, customer_email,
                movie_id, movie_title, show_date, show_time, seats, seat_count,
                total_amount, booking_timestamp, status, theatre,
                cancellation_timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
    connection.execute(
        "INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)",
        (_MIGRATION_NAME, datetime.now().isoformat(timespec="seconds")),
    )


def _reconcile_show_seats(connection: sqlite3.Connection) -> None:
    confirmed = connection.execute(
        "SELECT * FROM bookings WHERE UPPER(status) = 'CONFIRMED'"
    ).fetchall()
    for booking in confirmed:
        seats = _parse_seats(booking["seats"])
        key = (
            _normalized_show_part(booking["movie_title"]),
            _normalized_show_part(booking["theatre"] or DEFAULT_THEATRE),
            _normalized_show_part(booking["show_date"]),
            _normalized_show_part(booking["show_time"]),
        )
        for seat in seats:
            existing = connection.execute(
                """
                SELECT booking_id FROM show_seats
                WHERE movie_title = ? AND theatre = ? AND show_date = ?
                    AND show_time = ? AND seat_id = ?
                """,
                key + (seat,),
            ).fetchone()
            if existing and existing["booking_id"].casefold() != booking["booking_id"].casefold():
                raise DataStoreError(
                    "Two confirmed bookings claim the same seat; database "
                    "initialization stopped without changing booking records."
                )
            if not existing:
                connection.execute(
                    """
                    INSERT INTO show_seats (
                        movie_title, theatre, show_date, show_time, seat_id, booking_id
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    key + (seat, booking["booking_id"]),
                )


def init_db(
    db_path: Optional[str] = None,
    import_legacy: Optional[bool] = None,
    legacy_bookings_path: Optional[str] = None,
) -> None:
    path = _database_path(db_path)
    if import_legacy is None:
        import_legacy = path == _database_path(DB_FILE)
    if import_legacy and legacy_bookings_path is None:
        legacy_bookings_path = BOOKINGS_FILE

    with _INITIALIZATION_LOCK:
        if path in _INITIALIZED_PATHS and (
            not import_legacy or path in _INITIALIZED_LEGACY_PATHS
        ):
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        connection = _connect(path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            _create_schema(connection)
            if import_legacy:
                _import_legacy_bookings(connection, legacy_bookings_path)
            connection.execute(
                """
                DELETE FROM show_seats
                WHERE booking_id IN (
                    SELECT booking_id FROM bookings WHERE UPPER(status) != 'CONFIRMED'
                )
                """
            )
            _reconcile_show_seats(connection)
            connection.commit()
            _INITIALIZED_PATHS.add(path)
            if import_legacy:
                _INITIALIZED_LEGACY_PATHS.add(path)
        except BookingError:
            connection.rollback()
            _LOGGER.exception("Booking database initialization was stopped.")
            raise
        except sqlite3.Error as exc:
            connection.rollback()
            _LOGGER.exception("Could not initialize the booking database.")
            raise DataStoreError("The booking database could not be initialized.") from exc
        finally:
            connection.close()


def _ensure_initialized(db_path: Optional[str] = None) -> str:
    path = _database_path(db_path)
    with _INITIALIZATION_LOCK:
        initialized = path in _INITIALIZED_PATHS
        legacy_imported = path in _INITIALIZED_LEGACY_PATHS
    if not initialized or (path == _database_path(DB_FILE) and not legacy_imported):
        init_db(path)
    return path


def generate_booking_id() -> str:
    return "BK-" + uuid.uuid4().hex.upper()


def _write_movies(movies: List[dict]) -> None:
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix="movies-", suffix=".tmp", dir=DATA_DIR
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
            json.dump(movies, file, indent=4, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_path, MOVIES_FILE)
    except OSError as exc:
        _LOGGER.exception("Could not save the movie catalog.")
        raise DataStoreError("The movie catalog could not be saved.") from exc
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def get_all_movies() -> List[dict]:
    if os.path.exists(MOVIES_FILE):
        try:
            with open(MOVIES_FILE, "r", encoding="utf-8") as file:
                movies = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            _LOGGER.exception("Could not read the movie catalog.")
            raise DataStoreError("The movie catalog could not be read.") from exc
    else:
        movies = [
            {"title": "Interstellar", "genre": "Sci-Fi / Adventure", "duration": "2h 49m", "price": 250},
            {"title": "Inception", "genre": "Sci-Fi / Action", "duration": "2h 28m", "price": 220},
            {"title": "The Dark Knight", "genre": "Action / Crime / Drama", "duration": "2h 32m", "price": 200},
        ]
    if not isinstance(movies, list) or any(not isinstance(movie, dict) for movie in movies):
        raise DataStoreError("The movie catalog has an invalid structure.")

    normalized_movies = []
    for index, movie in enumerate(movies, 1):
        normalized = dict(movie)
        normalized.setdefault("id", index)
        normalized.setdefault("rating", "Not rated")
        normalized.setdefault("description", "")
        normalized.setdefault("showtimes", DEFAULT_SHOWTIMES)
        normalized.setdefault("poster_emoji", "🎬")
        normalized_movies.append(normalized)
    return normalized_movies


def get_movie_by_id(movie_id: int) -> Optional[dict]:
    return next(
        (movie for movie in get_all_movies() if movie.get("id") == movie_id),
        None,
    )


def get_movie_by_title(title: str) -> Optional[dict]:
    normalized_title = str(title).strip().casefold()
    return next(
        (
            movie
            for movie in get_all_movies()
            if str(movie.get("title", "")).strip().casefold() == normalized_title
        ),
        None,
    )


def add_movie(
    title: str,
    genre: str,
    duration: str,
    price: int,
    rating: str,
    description: str,
    showtimes: str,
    poster_emoji: str = "🎬",
) -> int:
    movies = get_all_movies()
    new_id = max((int(movie["id"]) for movie in movies), default=0) + 1
    movies.append(
        {
            "id": new_id,
            "title": title.strip(),
            "genre": genre.strip(),
            "duration": duration.strip(),
            "price": price,
            "rating": rating.strip(),
            "description": description.strip(),
            "showtimes": showtimes.strip(),
            "poster_emoji": poster_emoji,
        }
    )
    _write_movies(movies)
    return new_id


def delete_movie(movie_id: int) -> None:
    movies = [movie for movie in get_all_movies() if movie.get("id") != movie_id]
    _write_movies(movies)


def get_all_bookings(db_path: Optional[str] = None) -> List[Dict[str, object]]:
    path = _ensure_initialized(db_path)
    connection = _connect(path)
    try:
        rows = connection.execute("SELECT * FROM bookings ORDER BY id DESC").fetchall()
        return [_booking_from_row(row) for row in rows]
    except sqlite3.Error as exc:
        _LOGGER.exception("Could not load bookings.")
        raise DataStoreError("Bookings could not be loaded.") from exc
    finally:
        connection.close()


def get_booking_by_id(
    booking_id: Optional[str], db_path: Optional[str] = None
) -> Optional[Dict[str, object]]:
    if not isinstance(booking_id, str) or not booking_id.strip():
        return None
    path = _ensure_initialized(db_path)
    connection = _connect(path)
    try:
        row = connection.execute(
            "SELECT * FROM bookings WHERE UPPER(booking_id) = UPPER(?)",
            (booking_id.strip(),),
        ).fetchone()
        return _booking_from_row(row) if row else None
    except sqlite3.Error as exc:
        _LOGGER.exception("Could not look up a booking.")
        raise DataStoreError("The booking could not be looked up.") from exc
    finally:
        connection.close()


def get_booked_seats(
    movie_title: str,
    show_date: str,
    show_time: str,
    theatre: str = DEFAULT_THEATRE,
    db_path: Optional[str] = None,
) -> Set[str]:
    path = _ensure_initialized(db_path)
    key = (
        _normalized_show_part(movie_title),
        _normalized_show_part(theatre),
        _normalized_show_part(show_date),
        _normalized_show_part(show_time),
    )
    connection = _connect(path)
    try:
        rows = connection.execute(
            """
            SELECT seat_id FROM show_seats
            WHERE movie_title = ? AND theatre = ? AND show_date = ? AND show_time = ?
            """,
            key,
        ).fetchall()
        return {row["seat_id"] for row in rows}
    except sqlite3.Error as exc:
        _LOGGER.exception("Could not load reserved seats.")
        raise DataStoreError("Seat availability could not be loaded.") from exc
    finally:
        connection.close()


def create_booking(
    booking_id: Optional[str],
    customer_name: str,
    customer_phone: str,
    customer_email: str,
    movie_id: Optional[int],
    movie_title: str,
    show_date: str,
    show_time: str,
    seats: Sequence[str],
    total_amount: int,
    theatre: str = DEFAULT_THEATRE,
    db_path: Optional[str] = None,
) -> Dict[str, object]:
    name = str(customer_name or "").strip()
    title = str(movie_title or "").strip()
    date = str(show_date or "").strip()
    showtime = str(show_time or "").strip()
    venue = str(theatre or "").strip()
    email = str(customer_email or "").strip().lower()
    phone = str(customer_phone or "").strip()
    normalized_seats = _parse_seats(seats)
    if not name or len(name) > 120:
        raise InvalidBookingError("Enter a customer name (up to 120 characters).")
    if not title or not date or not showtime or not venue:
        raise InvalidBookingError("Movie, theatre, date, and showtime are required.")
    if email and not _EMAIL_PATTERN.fullmatch(email):
        raise InvalidBookingError("Enter a valid email address.")
    if phone and not _PHONE_PATTERN.fullmatch(phone):
        raise InvalidBookingError("Enter a valid phone number.")
    if isinstance(total_amount, bool) or not isinstance(total_amount, int) or total_amount < 0:
        raise InvalidBookingError("The total amount must be a non-negative whole number.")

    booking_reference = (
        generate_booking_id()
        if booking_id is None
        else str(booking_id).strip()
    )
    if not re.fullmatch(r"[A-Za-z0-9-]{4,40}", booking_reference):
        raise InvalidBookingError("The booking ID contains invalid characters.")

    path = _ensure_initialized(db_path)
    show_key = (
        _normalized_show_part(title),
        _normalized_show_part(venue),
        _normalized_show_part(date),
        _normalized_show_part(showtime),
    )
    connection = _connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        existing_id = connection.execute(
            "SELECT 1 FROM bookings WHERE UPPER(booking_id) = UPPER(?)",
            (booking_reference,),
        ).fetchone()
        if existing_id:
            raise BookingIdConflictError("That booking ID is already in use.")

        conflicts = connection.execute(
            """
            SELECT seat_id FROM show_seats
            WHERE movie_title = ? AND theatre = ? AND show_date = ? AND show_time = ?
                AND seat_id IN ({})
            """.format(",".join("?" for _ in normalized_seats)),
            show_key + tuple(normalized_seats),
        ).fetchall()
        if conflicts:
            taken = ", ".join(sorted(row["seat_id"] for row in conflicts))
            raise SeatUnavailableError(
                "These seats are already booked: {}.".format(taken)
            )

        resolved_movie_id = _movie_id_for_title(connection, title)
        if resolved_movie_id is None and movie_id is not None:
            matching_movie_id = connection.execute(
                "SELECT id FROM movies WHERE id = ?", (movie_id,)
            ).fetchone()
            if matching_movie_id:
                resolved_movie_id = matching_movie_id["id"]
        cursor = connection.execute(
            """
            INSERT INTO bookings (
                booking_id, customer_name, customer_phone, customer_email,
                movie_id, movie_title, show_date, show_time, seats, seat_count,
                total_amount, booking_timestamp, status, theatre,
                cancellation_timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'CONFIRMED', ?, NULL)
            """,
            (
                booking_reference,
                name,
                phone,
                email,
                resolved_movie_id,
                title,
                date,
                showtime,
                ", ".join(normalized_seats),
                len(normalized_seats),
                total_amount,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                venue,
            ),
        )
        connection.executemany(
            """
            INSERT INTO show_seats (
                movie_title, theatre, show_date, show_time, seat_id, booking_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [show_key + (seat, booking_reference) for seat in normalized_seats],
        )
        row = connection.execute(
            "SELECT * FROM bookings WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        connection.commit()
        return _booking_from_row(row)
    except BookingError:
        connection.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        connection.rollback()
        message = str(exc).casefold()
        if "show_seats" in message:
            raise SeatUnavailableError(
                "One or more selected seats have just been booked."
            ) from exc
        if "booking_id" in message:
            raise BookingIdConflictError("That booking ID is already in use.") from exc
        _LOGGER.exception("A booking constraint prevented the transaction.")
        raise DataStoreError("The booking could not be saved.") from exc
    except sqlite3.Error as exc:
        connection.rollback()
        _LOGGER.exception("Could not create a booking.")
        raise DataStoreError("The booking could not be saved.") from exc
    finally:
        connection.close()


def cancel_booking(
    booking_id: str, db_path: Optional[str] = None
) -> Dict[str, object]:
    if not isinstance(booking_id, str) or not booking_id.strip():
        raise BookingNotFoundError("Enter a valid booking ID.")
    path = _ensure_initialized(db_path)
    connection = _connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT * FROM bookings WHERE UPPER(booking_id) = UPPER(?)",
            (booking_id.strip(),),
        ).fetchone()
        if not row:
            raise BookingNotFoundError("No booking was found with that ID.")
        if _normalized_status(row["status"]) == "CANCELLED":
            raise BookingAlreadyCancelledError("This booking is already cancelled.")

        cancellation_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        connection.execute(
            """
            UPDATE bookings
            SET status = 'CANCELLED', cancellation_timestamp = ?
            WHERE id = ?
            """,
            (cancellation_time, row["id"]),
        )
        connection.execute(
            "DELETE FROM show_seats WHERE booking_id = ?", (row["booking_id"],)
        )
        updated = connection.execute(
            "SELECT * FROM bookings WHERE id = ?", (row["id"],)
        ).fetchone()
        connection.commit()
        return _booking_from_row(updated)
    except BookingError:
        connection.rollback()
        raise
    except sqlite3.Error as exc:
        connection.rollback()
        _LOGGER.exception("Could not cancel a booking.")
        raise DataStoreError("The booking could not be cancelled.") from exc
    finally:
        connection.close()


def search_bookings(
    query: str, db_path: Optional[str] = None
) -> List[Dict[str, object]]:
    normalized_query = str(query or "").strip().casefold()
    bookings = get_all_bookings(db_path)
    if not normalized_query:
        return bookings
    searchable_fields = (
        "booking_id",
        "customer_name",
        "customer_phone",
        "customer_email",
        "movie",
    )
    return [
        booking
        for booking in bookings
        if any(
            normalized_query in str(booking.get(field, "")).casefold()
            for field in searchable_fields
        )
    ]


def get_admin_stats(db_path: Optional[str] = None) -> Dict[str, object]:
    path = _ensure_initialized(db_path)
    connection = _connect(path)
    try:
        row = connection.execute(
            """
            SELECT
                SUM(CASE WHEN UPPER(status) = 'CONFIRMED' THEN 1 ELSE 0 END) AS confirmed,
                SUM(CASE WHEN UPPER(status) = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled,
                SUM(CASE WHEN UPPER(status) = 'CONFIRMED' THEN seat_count ELSE 0 END) AS tickets,
                SUM(CASE WHEN UPPER(status) = 'CONFIRMED' THEN total_amount ELSE 0 END) AS revenue
            FROM bookings
            """
        ).fetchone()
        return {
            "confirmed_bookings": row["confirmed"] or 0,
            "total_tickets": row["tickets"] or 0,
            "total_revenue": row["revenue"] or 0,
            "total_movies": len(get_all_movies()),
            "cancelled_bookings": row["cancelled"] or 0,
        }
    except sqlite3.Error as exc:
        _LOGGER.exception("Could not calculate booking statistics.")
        raise DataStoreError("Booking statistics could not be loaded.") from exc
    finally:
        connection.close()
