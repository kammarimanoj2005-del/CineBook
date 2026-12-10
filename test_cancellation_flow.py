import concurrent.futures
import json
import threading

import pytest

import database


@pytest.fixture
def db_path(tmp_path):
    path = str(tmp_path / "movie_booking.db")
    database.init_db(path, import_legacy=False)
    return path


def create_test_booking(db_path, booking_id, seats=("A1",), theatre=None):
    return database.create_booking(
        booking_id=booking_id,
        customer_name="Test Customer",
        customer_phone="",
        customer_email="test@example.com",
        movie_id=None,
        movie_title="Test Movie",
        show_date="Tue, 27 Oct 2026",
        show_time="10:30 AM",
        seats=seats,
        total_amount=250 * len(seats),
        theatre=theatre or database.DEFAULT_THEATRE,
        db_path=db_path,
    )


def test_successful_booking_and_persistence(db_path):
    booking = create_test_booking(db_path, "BK-SUCCESS-1", ("A1", "A2"))

    assert booking["booking_id"] == "BK-SUCCESS-1"
    assert booking["seats"] == ["A1", "A2"]
    assert booking["status"] == "CONFIRMED"
    assert database.get_booked_seats(
        "Test Movie", "Tue, 27 Oct 2026", "10:30 AM", db_path=db_path
    ) == {"A1", "A2"}
    assert database.get_booking_by_id("bk-success-1", db_path)["customer_name"] == "Test Customer"


def test_duplicate_seat_is_rejected(db_path):
    create_test_booking(db_path, "BK-FIRST-1", ("B3",))

    with pytest.raises(database.SeatUnavailableError):
        create_test_booking(db_path, "BK-SECOND-1", ("B3",))


def test_same_seat_can_be_booked_at_a_different_theatre(db_path):
    create_test_booking(db_path, "BK-VENUE-1", ("B4",))
    other_theatre = "Cinepolis: Grand (Audi 3)"

    booking = create_test_booking(
        db_path, "BK-VENUE-2", ("B4",), theatre=other_theatre
    )

    assert booking["theatre"] == other_theatre
    assert database.get_booked_seats(
        "Test Movie",
        "Tue, 27 Oct 2026",
        "10:30 AM",
        theatre=other_theatre,
        db_path=db_path,
    ) == {"B4"}


def test_invalid_or_repeated_seats_are_rejected(db_path):
    with pytest.raises(database.InvalidBookingError):
        create_test_booking(db_path, "BK-INVALID-1", ("F1",))
    with pytest.raises(database.InvalidBookingError):
        create_test_booking(db_path, "BK-INVALID-2", ("C2", "C2"))


def test_successful_cancellation_releases_seats(db_path):
    create_test_booking(db_path, "BK-CANCEL-1", ("C3", "C4"))

    cancelled = database.cancel_booking("BK-CANCEL-1", db_path)

    assert cancelled["status"] == "CANCELLED"
    assert cancelled["cancellation_timestamp"]
    assert database.get_booked_seats(
        "Test Movie", "Tue, 27 Oct 2026", "10:30 AM", db_path=db_path
    ) == set()
    assert database.get_booking_by_id("BK-CANCEL-1", db_path)["status"] == "CANCELLED"


def test_repeated_and_invalid_cancellations_are_rejected(db_path):
    create_test_booking(db_path, "BK-CANCEL-2")
    database.cancel_booking("BK-CANCEL-2", db_path)

    with pytest.raises(database.BookingAlreadyCancelledError):
        database.cancel_booking("BK-CANCEL-2", db_path)
    with pytest.raises(database.BookingNotFoundError):
        database.cancel_booking("BK-MISSING-1", db_path)
    with pytest.raises(database.BookingNotFoundError):
        database.cancel_booking("", db_path)
    assert database.get_booking_by_id("BK-MISSING-1", db_path) is None


def test_booking_ids_are_unique(db_path):
    create_test_booking(db_path, "BK-UNIQUE-1")

    with pytest.raises(database.BookingIdConflictError):
        create_test_booking(db_path, "bk-unique-1", ("A3",))


def test_booking_is_persisted_after_database_reinitialization(db_path):
    create_test_booking(db_path, "BK-PERSIST-1", ("D5",))

    database.init_db(db_path, import_legacy=False)

    assert database.get_booking_by_id("BK-PERSIST-1", db_path)["seats"] == ["D5"]


def test_legacy_json_bookings_are_imported_once_without_modifying_source(tmp_path):
    legacy_file = tmp_path / "bookings.json"
    legacy_rows = [
        {
            "booking_id": "BK-LEGACY-1",
            "customer_name": "Legacy Customer",
            "movie": "Test Movie",
            "theatre": "PVR: Nexus Mall (Audi 1)",
            "show_date": "Tue, 27 Oct 2026",
            "showtime": "10:30 AM",
            "seats": ["E1", "E2"],
            "ticket_count": 2,
            "total_price": 500,
            "timestamp": "2026-10-26 12:00:00",
            "status": "Confirmed",
        },
        {
            "booking_id": "BK-LEGACY-2",
            "customer_name": "Legacy Customer",
            "movie": "Test Movie",
            "date": "Tue, 27 Oct 2026",
            "showtime": "10:30 AM",
            "seats": ["E3"],
            "total_price": 250,
            "timestamp": "2026-10-26 12:00:00",
            "status": "Cancelled",
        },
    ]
    original_content = json.dumps(legacy_rows)
    legacy_file.write_text(original_content, encoding="utf-8")
    path = str(tmp_path / "migrated.db")

    database.init_db(path, import_legacy=True, legacy_bookings_path=str(legacy_file))
    database.init_db(path, import_legacy=True, legacy_bookings_path=str(legacy_file))

    rows = database.get_all_bookings(path)
    assert len(rows) == 2
    assert database.get_booked_seats(
        "Test Movie",
        "Tue, 27 Oct 2026",
        "10:30 AM",
        database.DEFAULT_THEATRE,
        path,
    ) == {"E1", "E2"}
    assert legacy_file.read_text(encoding="utf-8") == original_content


def test_concurrent_attempts_for_same_seat_only_confirm_one_booking(db_path):
    barrier = threading.Barrier(2)

    def attempt(booking_id):
        barrier.wait()
        try:
            create_test_booking(db_path, booking_id, ("E8",))
            return "confirmed"
        except database.SeatUnavailableError:
            return "unavailable"

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(
            executor.map(attempt, ("BK-CONCURRENT-1", "BK-CONCURRENT-2"))
        )

    assert sorted(outcomes) == ["confirmed", "unavailable"]
    confirmed = [
        booking
        for booking in database.get_all_bookings(db_path)
        if booking["status"] == "CONFIRMED"
    ]
    assert len(confirmed) == 1
