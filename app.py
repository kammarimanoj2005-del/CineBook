import html
import logging
from datetime import datetime, timedelta
from typing import List
import streamlit as st
import database
from local_auth import LocalAuthError, authenticate_user, register_user

LOGGER = logging.getLogger(__name__)
# ==========================================================
# Page Configuration
# ==========================================================
st.set_page_config(
    page_title="Movie Ticket Booking System",
    page_icon="🎬",
    layout="wide"
)

# ==========================================================
# Dark-Themed Styling Inspired by Movie Booking Apps
# ==========================================================
st.markdown("""
<style>
    /* BookMyShow-inspired visual system */
    :root {
        --brand: #f84464;
        --brand-dark: #e83a58;
        --ink: #1f1f1f;
        --muted: #666;
        --surface: #ffffff;
        --page: #f5f5f7;
    }

    .stApp {
        background: var(--page);
        color: var(--ink);
    }

    section[data-testid="stSidebar"] { display: none; }
    .block-container {
        max-width: 1180px;
        padding-top: 1.2rem;
        padding-bottom: 3rem;
    }

    .top-brand-bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        background: #333545;
        color: #fff;
        border-radius: 0 0 8px 8px;
        margin: -1.2rem -100vw 22px;
        padding: 12px calc(100vw - 590px);
        box-shadow: 0 2px 8px rgba(0,0,0,.12);
    }
    .brand-logo {
        font-size: 1.45rem;
        font-weight: 800;
        letter-spacing: -.5px;
    }
    .brand-logo span { color: var(--brand); }
    .nav-location {
        color: #e7e7e7;
        font-size: .9rem;
        border-right: 1px solid #666;
        padding-right: 18px;
    }

    .bms-nav {
        display: flex;
        gap: 8px;
        margin-bottom: 18px;
        border-bottom: 1px solid #e2e2e5;
    }
    .bms-nav button {
        border: 0 !important;
        border-radius: 0 !important;
        background: transparent !important;
        color: #555 !important;
        box-shadow: none !important;
        font-weight: 600 !important;
        padding: 10px 14px !important;
    }

    .hero-banner {
        border-radius: 12px;
        min-height: 210px;
        background:
            linear-gradient(90deg, rgba(17,19,28,.94) 0%, rgba(17,19,28,.76) 48%, rgba(17,19,28,.15) 100%),
            linear-gradient(135deg, #22253a 0%, #805f6d 100%);
        color: #fff;
        padding: 38px 44px;
        margin-bottom: 28px;
        box-shadow: 0 8px 24px rgba(31,31,31,.14);
    }
    .hero-banner h1 {
        margin: 0 0 8px;
        font-size: 2.15rem;
        color: #fff;
    }
    .hero-banner p {
        margin: 0;
        color: #d9d9d9;
        font-size: 1rem;
    }

    .section-heading {
        font-size: 1.45rem;
        font-weight: 800;
        color: #222;
        margin: 8px 0 16px;
    }

    /* Movie cards */
    .movie-card {
        background: var(--surface);
        border-radius: 10px;
        overflow: hidden;
        min-height: 390px;
        box-shadow: 0 3px 14px rgba(0,0,0,.10);
        border: 1px solid #ececef;
    }
    .movie-poster {
        height: 245px;
        display: flex;
        align-items: flex-end;
        padding: 18px;
        color: #fff;
        position: relative;
        background: linear-gradient(160deg, #26293a 0%, #667085 100%);
    }
    .poster-interstellar {
        background: linear-gradient(160deg, rgba(12,21,38,.15), rgba(8,10,20,.95)), linear-gradient(135deg, #0c2f52, #d4a568);
    }
    .poster-inception {
        background: linear-gradient(160deg, rgba(11,18,28,.15), rgba(8,10,16,.95)), linear-gradient(135deg, #263b4f, #9c6b4d);
    }
    .poster-dark-knight {
        background: linear-gradient(160deg, rgba(7,11,16,.15), rgba(5,7,10,.96)), linear-gradient(135deg, #172033, #4d626e);
    }
    .movie-rating {
        position: absolute;
        left: 14px;
        bottom: 14px;
        background: rgba(20,20,20,.76);
        border-radius: 5px;
        padding: 5px 8px;
        font-size: .82rem;
        font-weight: 700;
    }
    .movie-card-body {
        padding: 14px 14px 12px;
        min-height: 145px;
    }
    .movie-title {
        font-size: 1.08rem;
        font-weight: 800;
        color: #222;
        margin-bottom: 5px;
    }
    .movie-genre {
        color: #777;
        font-size: .82rem;
        margin-bottom: 7px;
    }
    .movie-detail {
        color: #777;
        font-size: .82rem;
    }
    .movie-price {
        color: var(--brand);
        font-size: 1rem;
        font-weight: 800;
        margin-top: 9px;
    }

    div[data-testid="stButton"] button {
        border-radius: 8px;
        font-weight: 700;
    }

    .booking-form {
        background: #fff;
        border: 1px solid #e7e7ea;
        border-radius: 10px;
        padding: 18px;
        box-shadow: 0 3px 12px rgba(0,0,0,.06);
    }
    .auth-card {
        max-width: 470px;
        margin: 28px auto;
        padding: 28px;
        background: #fff;
        border: 1px solid #e8e8ec;
        border-radius: 14px;
        box-shadow: 0 8px 28px rgba(0,0,0,.09);
    }
    .auth-card h2 {
        margin: 0 0 6px;
        color: #222;
        text-align: center;
    }
    .auth-caption {
        margin: 0 0 20px;
        color: #777;
        text-align: center;
    }

    /* Header styles */
    .app-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #f84464;
        text-align: center;
        margin-bottom: 5px;
    }
    
    .app-subtitle {
        text-align: center;
        color: #a0a5b5;
        font-size: 1rem;
        margin-bottom: 25px;
    }
    
    /* Movie Card style */
    .movie-box {
        background-color: #1c212e;
        border: 1px solid #2d3446;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 12px;
        min-height: 180px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    
    .movie-title {
        font-size: 1.25rem;
        font-weight: 600;
        color: #ffffff;
        margin-bottom: 6px;
    }
    
    .movie-genre {
        color: #f84464;
        font-size: 0.85rem;
        font-weight: 600;
        margin-bottom: 6px;
    }
    
    .movie-detail {
        color: #9da3b4;
        font-size: 0.9rem;
    }
    
    .movie-price {
        font-size: 1.15rem;
        font-weight: 700;
        color: #00e676;
        margin-top: 8px;
    }
    
    /* Cinema Screen Indicator */
    .screen-indicator {
        background: linear-gradient(180deg, rgba(248, 68, 100, 0.4) 0%, rgba(248, 68, 100, 0.05) 100%);
        border-top: 4px solid #f84464;
        border-radius: 50% 50% 0 0 / 20px 20px 0 0;
        height: 36px;
        text-align: center;
        color: #ff85a1;
        font-size: 0.85rem;
        letter-spacing: 4px;
        font-weight: 700;
        padding-top: 6px;
        margin: 15px auto 20px auto;
        width: 80%;
    }

    /* Invisible Seat Marker Elements */
    .seat-marker {
        display: none !important;
    }

    /* ==========================================================
       SEAT BUTTON COLORS (TARGETED VIA SIBLING SELECTOR)
       ========================================================== */

    /* 1. GREEN — Available: Default state for unbooked seats */
    div:has(> * > .seat-available) + div button,
    div[data-testid="stElementContainer"]:has(.seat-available) + div[data-testid="stElementContainer"] button {
        background-color: #28a745 !important;
        background: #28a745 !important;
        color: #ffffff !important;
        border: 2px solid #1e7e34 !important;
        font-weight: 700 !important;
        border-radius: 6px !important;
        height: 42px !important;
        min-height: 42px !important;
        width: 100% !important;
        transition: all 0.15s ease !important;
    }

    /* 2. BLUE — Hovering over an Available seat turns it BLUE */
    div:has(> * > .seat-available) + div button:hover,
    div[data-testid="stElementContainer"]:has(.seat-available) + div[data-testid="stElementContainer"] button:hover {
        background-color: #007bff !important;
        background: #007bff !important;
        border-color: #0056b3 !important;
        color: #ffffff !important;
        transform: scale(1.05) !important;
        box-shadow: 0 0 10px rgba(0, 123, 255, 0.7) !important;
    }

    /* 3. BLUE — Selected by current user */
    div:has(> * > .seat-selected) + div button,
    div[data-testid="stElementContainer"]:has(.seat-selected) + div[data-testid="stElementContainer"] button {
        background-color: #007bff !important;
        background: #007bff !important;
        color: #ffffff !important;
        border: 2px solid #0056b3 !important;
        font-weight: 700 !important;
        border-radius: 6px !important;
        height: 42px !important;
        min-height: 42px !important;
        width: 100% !important;
        box-shadow: 0 0 12px rgba(0, 123, 255, 0.85) !important;
    }
    div:has(> * > .seat-selected) + div button:hover,
    div[data-testid="stElementContainer"]:has(.seat-selected) + div[data-testid="stElementContainer"] button:hover {
        background-color: #0069d9 !important;
        border-color: #004085 !important;
        transform: scale(1.05) !important;
    }

    /* 4. RED — Booked and saved in JSON */
    div:has(> * > .seat-booked) + div button,
    div:has(> * > .seat-booked) + div button:disabled,
    div[data-testid="stElementContainer"]:has(.seat-booked) + div[data-testid="stElementContainer"] button,
    div[data-testid="stElementContainer"]:has(.seat-booked) + div[data-testid="stElementContainer"] button:disabled {
        background-color: #dc3545 !important;
        background: #dc3545 !important;
        color: #ffffff !important;
        border: 2px solid #bd2130 !important;
        font-weight: 700 !important;
        border-radius: 6px !important;
        height: 42px !important;
        min-height: 42px !important;
        width: 100% !important;
        opacity: 0.9 !important;
        cursor: not-allowed !important;
    }
    div:has(> * > .seat-booked) + div button:hover,
    div[data-testid="stElementContainer"]:has(.seat-booked) + div[data-testid="stElementContainer"] button:hover {
        background-color: #dc3545 !important;
        border-color: #bd2130 !important;
        transform: none !important;
        cursor: not-allowed !important;
    }

    /* Button Text Styling */
    div[data-testid="stElementContainer"]:has(.seat-marker) + div[data-testid="stElementContainer"] button p {
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    /* Digital Confirmation Box */
    .ticket-card {
        background: #1c212e;
        border: 2px dashed #f84464;
        border-radius: 12px;
        padding: 20px;
        margin-top: 15px;
        color: #ffffff;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================================
# File Paths and Booking Storage
# ==========================================================
try:
    database.init_db()
except database.BookingError as exc:
    st.error(f"Booking storage could not be initialized: {exc}")
    st.stop()

def load_movies():
    return database.get_all_movies()

def load_bookings():
    return database.get_all_bookings()

def get_booking_by_id(booking_id):
    return database.get_booking_by_id(booking_id)

def cancel_booking(booking_id):
    try:
        booking = database.cancel_booking(booking_id)
    except database.BookingAlreadyCancelledError as exc:
        return False, str(exc), database.get_booking_by_id(booking_id)
    except database.BookingError as exc:
        return False, str(exc), None
    return True, f"Booking {booking['booking_id']} successfully cancelled.", booking

def get_booked_seats(movie_title, theatre, show_date, showtime):
    return database.get_booked_seats(
        movie_title, show_date, showtime, theatre=theatre
    )

# ==========================================================
# Session State Initialization
# ==========================================================
if "selected_seats" not in st.session_state:
    st.session_state["selected_seats"] = set()
if "last_booking" not in st.session_state:
    st.session_state["last_booking"] = None
if "selected_movie_title" not in st.session_state:
    st.session_state["selected_movie_title"] = "Interstellar"
if "cancel_target_id" not in st.session_state:
    st.session_state["cancel_target_id"] = None
if "cancel_feedback" not in st.session_state:
    st.session_state["cancel_feedback"] = None
if st.session_state.get("auth_provider") != "local":
    st.session_state["auth_user"] = None
    st.session_state["auth_provider"] = "local"
elif "auth_user" not in st.session_state:
    st.session_state["auth_user"] = None
if "auth_mode" not in st.session_state:
    st.session_state["auth_mode"] = "Sign in"
if "auth_feedback" not in st.session_state:
    st.session_state["auth_feedback"] = None

if not st.session_state["auth_user"]:
    st.markdown("""
    <div class="top-brand-bar">
        <div class="brand-logo">movie<span>zo</span></div>
        <div class="nav-location">Hyderabad <span style="color:#aaa;">⌄</span></div>
    </div>
    """, unsafe_allow_html=True)
    auth_left, auth_panel, auth_right = st.columns([1, 1.25, 1])
    with auth_panel:
        st.markdown("<div class='auth-card'><h2>Welcome to moviezo</h2><p class='auth-caption'>Sign in to book tickets and view your bookings.</p></div>", unsafe_allow_html=True)
        if st.session_state.get("auth_feedback"):
            feedback = st.session_state.pop("auth_feedback")
            feedback_type = st.session_state.pop("auth_feedback_type", "success")
            if feedback_type == "warning":
                st.warning(feedback)
            else:
                st.success(feedback)
        mode_cols = st.columns(2)
        with mode_cols[0]:
            if st.button("Sign in", key="auth_signin_mode", use_container_width=True):
                st.session_state["auth_mode"] = "Sign in"
                st.rerun()
        with mode_cols[1]:
            if st.button("Create account", key="auth_signup_mode", use_container_width=True):
                st.session_state["auth_mode"] = "Create account"
                st.rerun()

        st.caption(
            "Accounts are stored locally. Email verification and email-based "
            "password recovery are not available."
        )

        if st.session_state["auth_mode"] == "Sign in":
            with st.form("signin_form"):
                login_email = st.text_input("Email", placeholder="you@example.com").strip().lower()
                login_password = st.text_input("Password", type="password")
                signin_submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)

            if signin_submitted:
                try:
                    st.session_state["auth_user"] = authenticate_user(
                        login_email, login_password
                    )
                except LocalAuthError as exc:
                    st.error(str(exc))
                else:
                    st.session_state["selected_seats"] = set()
                    st.session_state["last_booking"] = None
                    st.rerun()
        else:
            with st.form("signup_form"):
                signup_name = st.text_input("Full name", placeholder="Your name").strip()
                signup_email = st.text_input("Email", placeholder="you@example.com").strip().lower()
                signup_password = st.text_input("Password", type="password", help="Use at least 8 characters.")
                signup_confirm = st.text_input("Confirm password", type="password")
                signup_submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)

            if signup_submitted:
                if not signup_name:
                    st.error("Please enter your name.")
                elif signup_password != signup_confirm:
                    st.error("The passwords do not match.")
                else:
                    try:
                        st.session_state["auth_user"] = register_user(
                            signup_name, signup_email, signup_password
                        )
                    except LocalAuthError as exc:
                        st.error(str(exc))
                    else:
                        st.session_state["selected_seats"] = set()
                        st.session_state["last_booking"] = None
                        st.rerun()
    st.stop()

# ==========================================================
# Sidebar Navigation
# ==========================================================
if "app_section" not in st.session_state:
    st.session_state["app_section"] = "🎬 Movies"

st.markdown("""
<div class="top-brand-bar">
    <div class="brand-logo">movie<span>zo</span></div>
    <div class="nav-location">Hyderabad <span style="color:#aaa;">⌄</span></div>
</div>
""", unsafe_allow_html=True)

nav_cols = st.columns([1, 1, 5, 1.2])
with nav_cols[0]:
    if st.button("Movies", key="nav_movies", use_container_width=True):
        st.session_state["app_section"] = "🎬 Movies"
        st.rerun()
with nav_cols[1]:
    if st.button("My Tickets", key="nav_tickets", use_container_width=True):
        st.session_state["app_section"] = "📋 My Bookings"
        st.rerun()
with nav_cols[2]:
    st.caption(f"Signed in as **{st.session_state['auth_user']['name']}**")
with nav_cols[3]:
    if st.button("Sign out", key="signout_button", use_container_width=True):
        st.session_state["auth_feedback"] = "You have signed out."
        st.session_state["auth_feedback_type"] = "success"
        st.session_state["auth_user"] = None
        st.session_state["selected_seats"] = set()
        st.session_state["last_booking"] = None
        st.session_state["cancel_target_id"] = None
        st.rerun()

app_section = st.session_state["app_section"]

# ==========================================================
# SECTION 1: MOVIES & BOOK TICKETS
# ==========================================================
if app_section == "🎬 Movies":
    st.markdown("""
    <div class="hero-banner">
        <h1>Movies you love. Seats you choose.</h1>
        <p>Discover the latest releases and book your perfect cinema experience.</p>
    </div>
    """, unsafe_allow_html=True)

    movies = load_movies()

    # 1. Movie Listings with Book Tickets Buttons
    st.markdown("<div class='section-heading'>Now Showing</div>", unsafe_allow_html=True)
    cols = st.columns(len(movies))

    for idx, movie in enumerate(movies):
        with cols[idx]:
            poster_class = "poster-interstellar" if "Interstellar" in movie["title"] else "poster-inception" if "Inception" in movie["title"] else "poster-dark-knight"
            safe_movie_title = html.escape(str(movie["title"]), quote=True)
            safe_movie_genre = html.escape(str(movie.get("genre", "")), quote=True)
            safe_movie_duration = html.escape(str(movie.get("duration", "")), quote=True)
            safe_movie_price = html.escape(str(movie.get("price", "")), quote=True)
            st.markdown(f"""
            <div class="movie-card">
                <div class="movie-poster {poster_class}">
                    <div class="movie-rating">★ 4.5/5</div>
                </div>
                <div class="movie-card-body">
                    <div class="movie-title">{safe_movie_title}</div>
                    <div class="movie-genre">{safe_movie_genre}</div>
                    <div class="movie-detail">{safe_movie_duration} • UA</div>
                    <div class="movie-price">₹{safe_movie_price} onwards</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Clearly visible "Book Tickets" button for each movie
            if st.button("🎟️ Book Tickets", key=f"book_card_{movie['title']}", type="primary", use_container_width=True):
                st.session_state["selected_movie_title"] = movie["title"]
                st.session_state["selected_seats"] = set()
                st.session_state["last_booking"] = None
                st.rerun()

    st.markdown("---")

    # 2. Movie, Theatre, Date & Showtime Selection
    st.subheader("Select Show Details")

    movie_titles = [m["title"] for m in movies]
    default_m_idx = movie_titles.index(st.session_state["selected_movie_title"]) if st.session_state["selected_movie_title"] in movie_titles else 0

    theatres = [
        "PVR: Nexus Mall (Audi 1)",
        "INOX: City Centre (Audi 2)",
        "Cinepolis: Grand (Audi 3)"
    ]

    today = datetime.now().date()
    date_options = [(today + timedelta(days=i)).strftime("%a, %d %b %Y") for i in range(4)]
    showtimes = ["10:30 AM", "02:15 PM", "06:45 PM", "09:30 PM"]

    col_m, col_th, col_d, col_s = st.columns([1.3, 1.3, 1.1, 1.1])
    with col_m:
        selected_movie_title = st.selectbox("Movie:", movie_titles, index=default_m_idx)
        st.session_state["selected_movie_title"] = selected_movie_title
        selected_movie = next(m for m in movies if m["title"] == selected_movie_title)

    with col_th:
        selected_theatre = st.selectbox("Theatre:", theatres)

    with col_d:
        selected_date = st.selectbox("Show Date:", date_options)

    with col_s:
        selected_showtime = st.selectbox("Showtime:", showtimes)

    # Reset seat selection if user switches show parameters
    current_show_key = f"{selected_movie_title}_{selected_theatre}_{selected_date}_{selected_showtime}"
    if st.session_state.get("active_show_key") != current_show_key:
        st.session_state["active_show_key"] = current_show_key
        st.session_state["selected_seats"] = set()
        st.session_state["last_booking"] = None

    st.markdown("---")

    # 3. Interactive Cinema Seat Selection Layout
    st.subheader(f"💺 Seat Selection: {selected_movie_title}")
    st.caption(f"🎭 **{selected_theatre}** | 📅 **{selected_date}** at **{selected_showtime}** | Ticket Price: **₹{selected_movie['price']}**")

    # Screen Indicator
    st.markdown("<div class='screen-indicator'>📺 SCREEN</div>", unsafe_allow_html=True)

    # Color Legend
    st.markdown("""
    <div style="display: flex; justify-content: center; gap: 24px; margin-bottom: 22px; font-size: 0.9rem;">
        <div style="display: flex; align-items: center; gap: 8px;">
            <span style="display: inline-block; width: 16px; height: 16px; background: #28a745; border: 2px solid #1e7e34; border-radius: 4px;"></span>
            <span><strong>Green:</strong> Available (Hover turns Blue)</span>
        </div>
        <div style="display: flex; align-items: center; gap: 8px;">
            <span style="display: inline-block; width: 16px; height: 16px; background: #007bff; border: 2px solid #0056b3; border-radius: 4px;"></span>
            <span><strong>Blue:</strong> Selected</span>
        </div>
        <div style="display: flex; align-items: center; gap: 8px;">
            <span style="display: inline-block; width: 16px; height: 16px; background: #dc3545; border: 2px solid #bd2130; border-radius: 4px;"></span>
            <span><strong>Red:</strong> Booked (Unavailable)</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Callback to select / deselect seats
    def toggle_seat(seat_id):
        if seat_id in st.session_state["selected_seats"]:
            st.session_state["selected_seats"].remove(seat_id)
        else:
            st.session_state["selected_seats"].add(seat_id)

    # Fetch reserved seats from the shared SQLite store for this specific show.
    booked_seats = get_booked_seats(selected_movie_title, selected_theatre, selected_date, selected_showtime)

    # 5 Rows: A, B, C, D, E with 8 seats each
    rows = ["A", "B", "C", "D", "E"]
    seats_per_row = 8

    col_grid, col_summary = st.columns([1.8, 1.2])

    with col_grid:
        for r in rows:
            seat_cols = st.columns([0.6] + [1] * seats_per_row)
            seat_cols[0].markdown(f"<div style='text-align: center; font-weight: 700; line-height: 42px;'>{r}</div>", unsafe_allow_html=True)
            for num in range(1, seats_per_row + 1):
                seat_id = f"{r}{num}"
                with seat_cols[num]:
                    # Priority 1: Already booked for this show -> RED and disabled
                    if seat_id in booked_seats:
                        st.markdown('<div class="seat-marker seat-booked"></div>', unsafe_allow_html=True)
                        st.button(seat_id, key=f"btn_{seat_id}", disabled=True, use_container_width=True, help="Seat already booked")
                    # Priority 2: Selected by current user -> BLUE and clickable to deselect
                    elif seat_id in st.session_state["selected_seats"]:
                        st.markdown('<div class="seat-marker seat-selected"></div>', unsafe_allow_html=True)
                        st.button(f"✓ {seat_id}", key=f"btn_{seat_id}", on_click=toggle_seat, args=(seat_id,), use_container_width=True, help="Selected! Click to deselect")
                    # Priority 3: Available -> GREEN and hover turns BLUE
                    else:
                        st.markdown('<div class="seat-marker seat-available"></div>', unsafe_allow_html=True)
                        st.button(seat_id, key=f"btn_{seat_id}", on_click=toggle_seat, args=(seat_id,), use_container_width=True, help="Available! Click to select")

    # 4. Customer Details, Dynamic Price & Booking Confirmation
    with col_summary:
        st.subheader("Booking Summary")
        
        selected_list: List[str] = sorted(
            str(seat) for seat in st.session_state["selected_seats"]
        )
        num_seats = len(selected_list)
        ticket_price = int(selected_movie["price"])
        total_price = num_seats * ticket_price
        safe_movie_title = html.escape(str(selected_movie_title), quote=True)
        safe_theatre = html.escape(str(selected_theatre), quote=True)
        safe_date = html.escape(str(selected_date), quote=True)
        safe_showtime = html.escape(str(selected_showtime), quote=True)
        safe_ticket_price = html.escape(str(ticket_price), quote=True)
        safe_selected_seats = html.escape(", ".join(selected_list), quote=True)
        safe_selected_seats_html = safe_selected_seats or (
            '<span style="color:#888; font-weight:normal;">'
            "None (Click green seats to select)</span>"
        )

        st.markdown(f"""
        <div style="background-color: #1c212e; border: 1px solid #2d3446; border-radius: 10px; padding: 16px; margin-bottom: 15px;">
            <p style="margin: 0 0 6px 0;"><strong>🎬 Movie:</strong> {safe_movie_title}</p>
            <p style="margin: 0 0 6px 0;"><strong>🏛️ Theatre:</strong> {safe_theatre}</p>
            <p style="margin: 0 0 6px 0;"><strong>📅 Show Date:</strong> {safe_date}</p>
            <p style="margin: 0 0 6px 0;"><strong>🕒 Showtime:</strong> {safe_showtime}</p>
            <p style="margin: 0 0 6px 0;"><strong>🎟️ Ticket Price:</strong> ₹{safe_ticket_price} per seat</p>
            <hr style="border-color: #2d3446; margin: 10px 0;">
            <p style="margin: 0 0 4px 0;"><strong>Selected Seats:</strong> 
                <span style="color: #007bff; font-weight: 700; font-size: 1.05rem;">
                    {safe_selected_seats_html}
                </span>
            </p>
            <p style="margin: 0 0 6px 0;"><strong>Number of Tickets:</strong> {num_seats}</p>
            <p style="margin: 0; font-size: 1.25rem; font-weight: 700; color: #00e676;">
                Total Amount: ₹{total_price}
            </p>
        </div>
        """, unsafe_allow_html=True)

        customer_name = st.text_input(
            "Customer Name *:",
            placeholder="Enter your full name",
            value=st.session_state["auth_user"]["name"],
            key="cust_name_input"
        )

        # Confirm Booking Button
        if st.button("Confirm Booking", type="primary", use_container_width=True):
            if not selected_list:
                st.warning("⚠️ Please select at least one seat before confirming.")
            elif not customer_name.strip():
                st.warning("⚠️ Please enter customer name before confirming.")
            else:
                try:
                    new_booking = database.create_booking(
                        booking_id=str(database.generate_booking_id()),
                        customer_name=customer_name.strip(),
                        customer_phone="",
                        customer_email=str(
                            st.session_state["auth_user"]["email"]
                        ).strip().lower(),
                        movie_id=None,
                        movie_title=str(selected_movie_title),
                        show_date=str(selected_date),
                        show_time=str(selected_showtime),
                        seats=selected_list,
                        total_amount=int(total_price),
                        theatre=str(selected_theatre),
                    )
                except database.SeatUnavailableError as exc:
                    st.error(f"❌ Booking failed: {exc} Please choose different seats.")
                except database.BookingError as exc:
                    LOGGER.exception("Booking could not be completed.")
                    st.error(f"❌ Booking failed: {exc}")
                else:
                    st.session_state["last_booking"] = new_booking
                    st.session_state["selected_seats"] = set()
                    st.rerun()

        # Display Confirmation Card upon Successful Booking
        if st.session_state.get("last_booking"):
            b = st.session_state["last_booking"]
            st.success(f"🎉 Booking Confirmed! Booking ID: **{b['booking_id']}**")
            safe_booking_id = html.escape(str(b["booking_id"]), quote=True)
            safe_customer_name = html.escape(str(b["customer_name"]), quote=True)
            safe_booking_movie = html.escape(str(b["movie"]), quote=True)
            safe_booking_theatre = html.escape(str(b["theatre"]), quote=True)
            safe_booking_date = html.escape(str(b["show_date"]), quote=True)
            safe_booking_showtime = html.escape(str(b["showtime"]), quote=True)
            safe_booking_seats = html.escape(", ".join(b["seats"]), quote=True)
            safe_booking_total = html.escape(str(b["total_price"]), quote=True)
            safe_booking_status = html.escape(str(b["status"]), quote=True)
            safe_booking_timestamp = html.escape(str(b["timestamp"]), quote=True)
            st.markdown(f"""
            <div class="ticket-card">
                <h4 style="margin: 0 0 10px 0; color: #f84464;">🎟️ Cinema Booking Confirmation</h4>
                <p style="margin: 0 0 4px 0;"><strong>Booking ID:</strong> {safe_booking_id}</p>
                <p style="margin: 0 0 4px 0;"><strong>Customer Name:</strong> {safe_customer_name}</p>
                <p style="margin: 0 0 4px 0;"><strong>Movie:</strong> {safe_booking_movie}</p>
                <p style="margin: 0 0 4px 0;"><strong>Theatre:</strong> {safe_booking_theatre}</p>
                <p style="margin: 0 0 4px 0;"><strong>Show Date:</strong> {safe_booking_date}</p>
                <p style="margin: 0 0 4px 0;"><strong>Showtime:</strong> {safe_booking_showtime}</p>
                <p style="margin: 0 0 4px 0;"><strong>Seats:</strong> <span style="color: #00e676; font-weight: bold;">{safe_booking_seats}</span> ({b['ticket_count']} Tickets)</p>
                <p style="margin: 0 0 4px 0;"><strong>Total Amount:</strong> <span style="color: #00e676; font-weight: bold;">₹{safe_booking_total}</span></p>
                <p style="margin: 0 0 4px 0;"><strong>Status:</strong> <span style="color: #00e676; font-weight: bold;">{safe_booking_status}</span></p>
                <p style="margin: 0; font-size: 0.8rem; color: #a0a5b5;">Booked on: {safe_booking_timestamp}</p>
            </div>
            """, unsafe_allow_html=True)

# ==========================================================
# SECTION 2: MY BOOKINGS
# ==========================================================
elif app_section == "📋 My Bookings":
    st.markdown("<div class='app-header'>📋 My Bookings</div>", unsafe_allow_html=True)
    st.markdown("<div class='app-subtitle'>View your complete movie ticket reservation history and manage bookings</div>", unsafe_allow_html=True)
    st.markdown("---")

    # Display Feedback / Cancellation Alert
    if st.session_state.get("cancel_feedback"):
        fb = st.session_state.pop("cancel_feedback", None)
        if fb:
            if fb.get("type") == "success":
                st.success(f"🎉 **Cancellation Successful!** Booking Reference **{fb['booking_id']}** has been cancelled.")
                st.info(f"Released Seats: **{', '.join(fb.get('seats', []))}** for **{fb.get('movie')}** ({fb.get('show_date')} at {fb.get('showtime')}) have been released and are now available for booking.")
                st.markdown("""
                <div style="background-color: rgba(255, 193, 7, 0.12); border-left: 4px solid #ffc107; padding: 10px 14px; border-radius: 6px; margin-bottom: 16px; font-size: 0.9rem; color: #ffeb3b;">
                    ℹ️ <strong>Demo Refund Notice:</strong> This application operates in demonstration mode. No real monetary payment was charged, and no actual refund has been processed.
                </div>
                """, unsafe_allow_html=True)
            elif fb.get("type") == "warning":
                st.warning(f"⚠️ {fb.get('text')}")
            else:
                st.error(f"❌ {fb.get('text')}")

    account_email = st.session_state["auth_user"]["email"]
    all_bookings = [
        booking for booking in load_bookings()
        if str(booking.get("customer_email", "")).strip().lower() == account_email
    ]

    if not all_bookings:
        st.info("You don’t have any bookings yet. Choose a movie and reserve your first ticket!")
        st.caption("Bookings made before accounts were added aren’t linked to an account and won’t appear here.")
    else:
        # Search and Manual Lookup Controls
        col_search, col_lookup = st.columns([1.6, 1.4])
        with col_search:
            search_query = st.text_input("🔍 Search by Booking ID or Customer Name:", placeholder="e.g., BK-123456 or John", key="search_query_input").strip().lower()

        with col_lookup:
            with st.expander("🎫 Cancel Booking by Reference ID"):
                m_col1, m_col2 = st.columns([2, 1])
                with m_col1:
                    manual_id_input = st.text_input("Enter Booking ID:", placeholder="e.g., BK-386840", key="manual_cancel_input").strip()
                with m_col2:
                    st.write("")
                    manual_submit = st.button("Cancel Booking", key="btn_manual_cancel_submit", use_container_width=True)

                if manual_submit:
                    if not manual_id_input:
                        st.error("⚠️ Please enter a Booking ID to cancel.")
                    else:
                        target = get_booking_by_id(manual_id_input)
                        if not target or str(target.get("customer_email", "")).strip().lower() != account_email:
                            st.error("❌ No booking with that reference was found in your account.")
                        elif str(target.get("status", "Confirmed")).strip().lower() == "cancelled":
                            st.warning(f"⚠️ Booking '{target['booking_id']}' is already cancelled. Cancelled bookings cannot be cancelled again.")
                        else:
                            st.session_state["cancel_target_id"] = target["booking_id"]
                            st.rerun()

        filtered_bookings = all_bookings
        if search_query:
            filtered_bookings = [
                b for b in all_bookings
                if search_query in b.get("booking_id", "").lower() or search_query in b.get("customer_name", "").lower()
            ]

        st.write(f"Displaying **{len(filtered_bookings)}** booking(s):")

        # Show bookings in reverse chronological order (newest first)
        for b in reversed(filtered_bookings):
            seats_list = b.get("seats", [])
            if isinstance(seats_list, str):
                seats_list = [s.strip() for s in seats_list.split(",") if s.strip()]
            seats_str = ", ".join(seats_list)
            ticket_num = b.get("ticket_count", len(seats_list))
            theatre_name = b.get("theatre", "PVR: Nexus Mall (Audi 1)")
            date_name = b.get("show_date") or b.get("date", "Today")
            raw_status = str(b.get("status", "Confirmed")).strip()
            is_confirmed = (raw_status.lower() == "confirmed")
            status_display = "Confirmed" if is_confirmed else "Cancelled"
            border_color = "#00e676" if is_confirmed else "#dc3545"
            badge_bg = "rgba(0, 230, 118, 0.15)" if is_confirmed else "rgba(220, 53, 69, 0.15)"
            badge_color = "#00e676" if is_confirmed else "#dc3545"
            safe_booking_movie = html.escape(str(b.get("movie", "")), quote=True)
            safe_theatre_name = html.escape(str(theatre_name), quote=True)
            safe_booking_id = html.escape(str(b.get("booking_id", "")), quote=True)
            safe_customer_name = html.escape(str(b.get("customer_name", "")), quote=True)
            safe_date_name = html.escape(str(date_name), quote=True)
            safe_booking_showtime = html.escape(str(b.get("showtime", "")), quote=True)
            safe_seats_str = html.escape(seats_str, quote=True)
            safe_ticket_num = html.escape(str(ticket_num), quote=True)
            safe_total_price = html.escape(str(b.get("total_price", "")), quote=True)
            safe_timestamp = html.escape(str(b.get("timestamp", "")), quote=True)
            safe_cancelled_at = html.escape(
                str(b.get("cancellation_timestamp", "Prior to show")), quote=True
            )

            st.markdown(f"""
            <div style="background-color: #1c212e; border: 1px solid #2d3446; border-left: 5px solid {border_color}; border-radius: 10px; padding: 18px; margin-bottom: 12px;">
                <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px dashed #2d3446; padding-bottom: 10px; margin-bottom: 12px;">
                    <div>
                        <span style="font-size: 1.2rem; font-weight: 700; color: #ffffff;">{safe_booking_movie}</span>
                        <span style="color: #a0a5b5; font-size: 0.9rem; margin-left: 12px;">({safe_theatre_name})</span>
                    </div>
                    <div>
                        <span style="background: {badge_bg}; color: {badge_color}; border: 1px solid {badge_color}; padding: 3px 10px; border-radius: 6px; font-size: 0.85rem; font-weight: 700;">
                            {status_display}
                        </span>
                    </div>
                </div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 0.92rem; color: #d1d5db;">
                    <div><strong>Booking ID:</strong> <span style="color: #ff85a1; font-weight: 600;">{safe_booking_id}</span></div>
                    <div><strong>Customer:</strong> {safe_customer_name}</div>
                    <div><strong>Show Date:</strong> {safe_date_name}</div>
                    <div><strong>Showtime:</strong> {safe_booking_showtime}</div>
                    <div><strong>Seats:</strong> <span style="color: #007bff; font-weight: bold;">{safe_seats_str}</span> ({safe_ticket_num} Tickets)</div>
                    <div><strong>Total Amount:</strong> <span style="color: #00e676; font-weight: bold;">₹{safe_total_price}</span></div>
                </div>
                <div style="display: flex; justify-content: space-between; font-size: 0.8rem; color: #71717a; margin-top: 10px;">
                    <span>Reservation Timestamp: {safe_timestamp}</span>
                    {f"<span style='color: #ef4444; font-weight: 600;'>Cancelled at: {safe_cancelled_at}</span>" if not is_confirmed else ""}
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Cancellation Confirmation Box if this booking was selected for cancellation
            if st.session_state.get("cancel_target_id") == b["booking_id"]:
                st.markdown(f"""
                <div style="background-color: #241c24; border: 2px solid #dc3545; border-radius: 10px; padding: 18px; margin-top: -6px; margin-bottom: 18px;">
                    <h4 style="color: #ff4d6d; margin: 0 0 10px 0;">⚠️ Confirm Ticket Cancellation</h4>
                    <p style="margin: 0 0 8px 0; color: #ffffff;">Are you sure you want to cancel the following reservation?</p>
                    <ul style="color: #d1d5db; margin: 0 0 12px 20px; line-height: 1.6;">
                        <li><strong>Booking ID:</strong> <span style="color: #ff85a1; font-weight: 600;">{safe_booking_id}</span></li>
                        <li><strong>Movie:</strong> {safe_booking_movie}</li>
                        <li><strong>Theatre:</strong> {safe_theatre_name}</li>
                        <li><strong>Show Date & Time:</strong> {safe_date_name} at {safe_booking_showtime}</li>
                        <li><strong>Seats to Release:</strong> <span style="color: #007bff; font-weight: bold;">{safe_seats_str}</span> ({safe_ticket_num} Seats)</li>
                        <li><strong>Total Amount:</strong> <span style="color: #00e676; font-weight: bold;">₹{safe_total_price}</span></li>
                    </ul>
                    <div style="background-color: rgba(255, 193, 7, 0.1); border-left: 4px solid #ffc107; padding: 10px 14px; border-radius: 4px; margin-bottom: 15px; font-size: 0.88rem; color: #ffeb3b;">
                        ℹ️ <strong>Demo Cancellation Policy:</strong> This is a simulation demo. No real monetary refund is processed. All reserved seats will be released immediately and made available for other users to book.
                    </div>
                </div>
                """, unsafe_allow_html=True)

                col_yes, col_no, col_fill = st.columns([1.5, 1.5, 3])
                with col_yes:
                    if st.button("✅ Yes, Confirm Cancellation", key=f"confirm_yes_{b['booking_id']}", type="primary", use_container_width=True):
                        success, msg, cancelled_b = cancel_booking(b["booking_id"])
                        if success:
                            st.session_state["cancel_feedback"] = {
                                "type": "success",
                                "booking_id": b["booking_id"],
                                "movie": b["movie"],
                                "show_date": date_name,
                                "showtime": b["showtime"],
                                "seats": seats_list,
                                "total_price": b["total_price"]
                            }
                        else:
                            st.session_state["cancel_feedback"] = {
                                "type": "error",
                                "text": msg
                            }
                        st.session_state["cancel_target_id"] = None
                        st.rerun()

                with col_no:
                    if st.button("❌ No, Keep Booking", key=f"confirm_no_{b['booking_id']}", use_container_width=True):
                        st.session_state["cancel_target_id"] = None
                        st.rerun()

            elif is_confirmed:
                col_sp, col_btn = st.columns([3.5, 1.5])
                with col_btn:
                    if st.button("🚫 Cancel Ticket", key=f"btn_cancel_{b['booking_id']}", use_container_width=True):
                        st.session_state["cancel_target_id"] = b["booking_id"]
                        st.rerun()
