# 🎬 Movie Ticket Booking System

A cinema movie ticket booking application inspired by modern Indian movie booking platforms (BookMyShow) built using **Python**, **Streamlit**, and **SQLite** booking persistence. The movie catalogue remains in `movies.json`.

---

## 🎨 Seat Color Specification

| Color | Status | Behavior |
| :--- | :--- | :--- |
| 🟢 **Green** (`#28a745`) | **Available** | Seat is available for booking. Hover turns blue. Click to select. |
| 🔴 **Red** (`#dc3545`) | **Already Booked** | Seat has already been booked for this show. Permanently disabled and unclickable. |
| 🔵 **Blue** (`#007bff`) | **Selected** | Seat is chosen by the user prior to confirmation. Click again to deselect. |

---

## 📌 Features

1. **🎬 Now Showing & Book Tickets Option**
   - Displays sample movies: *Interstellar* (₹250), *Inception* (₹220), and *The Dark Knight* (₹200).
   - Each movie card includes a prominent **"🎟️ Book Tickets"** button.
   - Clicking opens the show and seat selection for that specific movie.

2. **🏛️ Show Details Selection**
   - **Movie:** Auto-selected or chosen via dropdown.
   - **Theatre:** *PVR: Nexus Mall*, *INOX: City Centre*, or *Cinepolis: Grand*.
   - **Show Date:** Next 4 days (Today, Tomorrow, +2 Days).
   - **Showtime:** *10:30 AM*, *02:15 PM*, *06:45 PM*, or *09:30 PM*.

3. **💺 Interactive Seat Matrix (40 Seats)**
   - 5 Rows: `A` to `E`, 8 seats per row (`A1` through `E8`).
   - `📺 SCREEN` indicator displayed above the seats.
   - Individually selectable buttons with instant toggle.

4. **💰 Customer Details & Dynamic Price Calculation**
   - Customer Name input.
   - Dynamic calculation:
     $$\text{Total Amount} = \text{Number of Selected Seats} \times \text{Movie Price}$$
   - Displays selected seat numbers and number of tickets.

5. **✅ Booking Confirmation & Transactional Storage**
   - Validates customer name and at least one seat selected.
   - Generates a unique Booking Reference ID.
   - Stores each booking and its seat reservations together in `movie_booking.db`.
   - SQLite transactions and a unique show-seat constraint prevent concurrent double-booking.

6. **🔐 Local Accounts**
   - Create an account with your name, email, and password, then sign in or out from the app.
   - Accounts are stored in the local `users.json` file with salted password hashes.
   - New bookings are linked to the signed-in account.
   - Existing SHA-256 account hashes are upgraded to PBKDF2 after a successful sign-in.
   - Email verification and email-based password recovery are not available.

7. **📋 My Tickets**
   - Displays the signed-in user's bookings with Booking ID, Customer Name, Movie, Theatre, Date, Showtime, Seats, Ticket Count, Total Amount, and Status.
   - Includes real-time search filter by Booking ID or Customer Name.
   - Older bookings are preserved; bookings without an account email are not linked to an account and do not appear in My Tickets.

## Booking data and migration

On the first launch after upgrading, records from `bookings.json` are imported into the existing `movie_booking.db` alongside its existing records. The migration is transactional and runs once; it stops rather than discarding records if an ID or active seat conflict is found. `bookings.json` is left unchanged as a legacy archive. New bookings and cancellations are stored in SQLite and shared by the Streamlit app and CLI. Local accounts are stored in `users.json`; existing account records are preserved.

Run the focused booking tests with:

```powershell
python -m pytest -q
```

---

## 🚀 How to Run the Application

In your terminal or command prompt:
```powershell
python -m streamlit run app.py
```

Open your browser at:
👉 **[http://localhost:8501](http://localhost:8501)**

On first use, select **Create account**. Use that email and password on subsequent visits to sign in.

Accounts are stored locally in `users.json`. Passwords are hashed with PBKDF2; older SHA-256 hashes are upgraded on successful sign-in. There is no email verification or password-recovery service, so users who forget a password need help from the local application administrator.

Movie data remains in `movies.json`, and bookings and seat reservations remain in `movie_booking.db`. `bookings.json` is retained as a legacy archive. Only bookings with a matching account email appear under My Tickets.
