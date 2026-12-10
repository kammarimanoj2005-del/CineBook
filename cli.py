import sys
from datetime import datetime, timedelta
import database

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ANSI Terminal Color Codes
GREEN = "\033[92m"
RED = "\033[91m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"

def print_header(title):
    print("\n" + "=" * 60)
    print(f"🎬  {title.center(54)}  🎬")
    print("=" * 60)

def display_movies():
    movies = database.get_all_movies()
    print_header("AVAILABLE MOVIES & PRICES")
    for idx, m in enumerate(movies, 1):
        print(f"\n[{idx}] {m['title']} ({m.get('rating', '8.5/10')})")
        print(f"    🎭 Genre:    {m['genre']}")
        print(f"    ⏱️ Duration: {m['duration']}")
        print(f"    💰 Price:    ₹{m['price']} per ticket")
        print(f"    🕒 Shows:    {m['showtimes']}")
        print(f"    📖 Plot:     {m['description']}")

def render_seating_layout(booked_seats, selected_seats):
    rows = ["A", "B", "C", "D", "E"]
    cols = 8

    print("\n" + " " * 12 + "📺 =================== SCREEN THIS WAY =================== 📺\n")

    # Column numbers header
    header = "       " + "   ".join([f"[{i}]" for i in range(1, cols + 1)])
    print(header)
    print("     " + "-" * 42)

    for r in rows:
        row_str = f"  {BOLD}{r}{RESET}  | "
        for c in range(1, cols + 1):
            seat_id = f"{r}{c}"
            if seat_id in booked_seats:
                # Red: Booked
                row_str += f"{RED}[{seat_id}]{RESET} "
            elif seat_id in selected_seats:
                # Blue: Selected
                row_str += f"{BLUE}[{seat_id}]{RESET} "
            else:
                # Green: Available
                row_str += f"{GREEN}[{seat_id}]{RESET} "
        print(row_str)

    print("     " + "-" * 42)
    # Legend
    print(f"\n  LEGEND:  {GREEN}■ Green = Available{RESET}  |  {RED}■ Red = Booked{RESET}  |  {BLUE}■ Blue = Selected{RESET}\n")

def book_tickets_cli():
    movies = database.get_all_movies()
    print_header("BOOK MOVIE TICKETS")
    print("Select a Movie:")
    for idx, m in enumerate(movies, 1):
        print(f"  [{idx}] {m['title']} - ₹{m['price']}")

    while True:
        choice = input("\nEnter movie number (or '0' to back): ").strip()
        if choice == "0":
            return
        if choice.isdigit() and 1 <= int(choice) <= len(movies):
            selected_movie = movies[int(choice) - 1]
            break
        print("Invalid movie selection. Try again.")

    # Select Date
    today = datetime.now().date()
    dates = [today + timedelta(days=i) for i in range(4)]
    date_labels = [d.strftime("%a, %d %b %Y") for d in dates]
    print("\nSelect Screening Date:")
    for idx, d_lbl in enumerate(date_labels, 1):
        print(f"  [{idx}] {d_lbl}")

    while True:
        d_choice = input("\nEnter date number: ").strip()
        if d_choice.isdigit() and 1 <= int(d_choice) <= len(date_labels):
            selected_date = date_labels[int(d_choice) - 1]
            break
        print("Invalid date selection. Try again.")

    # Select Showtime
    showtimes = [t.strip() for t in selected_movie["showtimes"].split(",") if t.strip()]
    print("\nSelect Showtime:")
    for idx, t in enumerate(showtimes, 1):
        print(f"  [{idx}] {t}")

    while True:
        t_choice = input("\nEnter showtime number: ").strip()
        if t_choice.isdigit() and 1 <= int(t_choice) <= len(showtimes):
            selected_showtime = showtimes[int(t_choice) - 1]
            break
        print("Invalid showtime selection. Try again.")

    # Interactive Seat Selection Loop
    selected_seats = set()
    while True:
        booked_seats = database.get_booked_seats(selected_movie["title"], selected_date, selected_showtime)
        print_header(f"{selected_movie['title']} | {selected_date} | {selected_showtime}")
        render_seating_layout(booked_seats, selected_seats)

        selected_list = sorted(list(selected_seats))
        total_price = len(selected_seats) * selected_movie["price"]

        print(f"  Current Selection: {BLUE}{', '.join(selected_list) if selected_list else 'None'}{RESET}")
        print(f"  Tickets Count:     {len(selected_seats)}")
        print(f"  Total Price:       {GREEN}₹{total_price}{RESET}")
        print("\n  Commands:")
        print("    • Enter a seat code (e.g., A1, B4) to select or deselect it")
        print("    • Type 'DONE' to proceed to checkout")
        print("    • Type 'CANCEL' to abort booking")

        action = input("\n👉 Enter seat ID or command: ").strip().upper()

        if action == "CANCEL":
            print("\n❌ Booking aborted.")
            return

        if action == "DONE":
            if not selected_seats:
                print("\n⚠️ You must select at least one seat before confirming.")
                input("Press Enter to continue...")
                continue
            break

        # Validate Seat ID format (Rows A-E, cols 1-8)
        if len(action) == 2 and action[0] in "ABCDE" and action[1] in "12345678":
            if action in booked_seats:
                print(f"\n{RED}❌ Seat {action} is already booked! Please pick an available green seat.{RESET}")
                input("Press Enter to continue...")
            elif action in selected_seats:
                selected_seats.remove(action)
                print(f"\nSeat {action} deselected.")
            else:
                selected_seats.add(action)
                print(f"\nSeat {action} selected.")
        else:
            print("\n⚠️ Invalid seat code! Use Row (A-E) and Seat (1-8), e.g., A1, B3.")
            input("Press Enter to continue...")

    # Checkout
    print("\n" + "-" * 50)
    print("CUSTOMER DETAILS")
    print("-" * 50)
    name = input("Enter Full Name: ").strip()
    while not name:
        name = input("Name cannot be empty. Enter Full Name: ").strip()

    phone = input("Enter Phone Number: ").strip()
    while not phone:
        phone = input("Phone cannot be empty. Enter Phone Number: ").strip()

    email = input("Enter Email (Optional): ").strip()

    try:
        booking = database.create_booking(
            booking_id=database.generate_booking_id(),
            customer_name=name,
            customer_phone=phone,
            customer_email=email,
            movie_id=None,
            movie_title=selected_movie["title"],
            show_date=selected_date,
            show_time=selected_showtime,
            seats=sorted(selected_seats),
            total_amount=total_price,
        )
    except database.BookingError as exc:
        print(f"\n{RED}❌ Booking Failed: {exc}{RESET}")
    else:
        print_header("🎉 BOOKING CONFIRMED! 🎉")
        print(f"  Booking Reference ID: {BOLD}{booking['booking_id']}{RESET}")
        print(f"  Customer Name:        {name}")
        print(f"  Movie:                {selected_movie['title']}")
        print(f"  Date & Time:          {selected_date} at {selected_showtime}")
        print(f"  Reserved Seats:       {BLUE}{', '.join(sorted(list(selected_seats)))}{RESET}")
        print(f"  Total Amount Paid:    {GREEN}₹{total_price}{RESET}")
        print("  Saved To:             movie_booking.db")
        print("\n  Your seats are reserved transactionally in the hall.")

    input("\nPress Enter to return to main menu...")

def view_bookings_cli():
    print_header("MY BOOKINGS & HISTORY")
    bookings = database.get_all_bookings()
    if not bookings:
        print("No bookings found in the system yet.")
        input("\nPress Enter to return...")
        return

    query = input("Search by Booking ID or Phone (or press Enter to view all): ").strip()
    if query:
        results = database.search_bookings(query)
    else:
        results = bookings

    if not results:
        print(f"No bookings found matching '{query}'.")
    else:
        print(f"\nFound {len(results)} booking(s):\n")
        for b in results:
            status_color = RED if b["status"] == "CANCELLED" else GREEN
            print(f"  • [{b['booking_id']}] {b['movie']} | Status: {status_color}{b['status']}{RESET}")
            print(f"    Customer: {b['customer_name']} ({b['customer_phone']})")
            print(f"    Show:     {b['show_date']} at {b['showtime']}")
            print(f"    Seats:    {', '.join(b['seats'])} ({b['ticket_count']} Seats)")
            print(f"    Amount:   ₹{b['total_price']}")
            print(f"    Date:     {b['timestamp']}")
            print("  " + "-" * 50)

    input("\nPress Enter to return to main menu...")

def cancel_booking_cli():
    print_header("CANCEL A BOOKING")
    b_id = input("Enter Booking Reference ID to cancel: ").strip()
    if not b_id:
        print("Booking ID cannot be empty.")
        input("Press Enter to return...")
        return

    booking = database.get_booking_by_id(b_id)
    if not booking:
        print(f"\n{RED}❌ No booking found with ID '{b_id}'.{RESET}")
    elif booking["status"] == "CANCELLED":
        print(f"\n⚠️ Booking '{b_id}' is already cancelled.")
    else:
        confirm = input(f"Are you sure you want to cancel booking for {booking['movie']} ({', '.join(booking['seats'])})? (y/N): ").strip().lower()
        if confirm == "y":
            try:
                cancelled = database.cancel_booking(b_id)
            except database.BookingError as exc:
                print(f"\n{RED}❌ Cancellation failed: {exc}{RESET}")
            else:
                print(f"\n{GREEN}✅ Booking {cancelled['booking_id']} successfully cancelled.{RESET}")
                print(f"Seats [{', '.join(cancelled['seats'])}] have been released and are now Available (Green) again.")
        else:
            print("Cancellation cancelled.")

    input("\nPress Enter to return to main menu...")

def main():
    database.init_db()
    while True:
        print_header("MOVIE TICKET BOOKING SYSTEM")
        print("  [1] 🎬 View Available Movies & Prices")
        print("  [2] 🎟️ Book Movie Tickets (Interactive Hall & Seats)")
        print("  [3] 🔍 View My Bookings / History")
        print("  [4] ❌ Cancel a Booking")
        print("  [5] 🚪 Exit Application")
        print("-" * 60)

        choice = input("Enter your choice (1-5): ").strip()
        if choice == "1":
            display_movies()
            input("\nPress Enter to return to main menu...")
        elif choice == "2":
            book_tickets_cli()
        elif choice == "3":
            view_bookings_cli()
        elif choice == "4":
            cancel_booking_cli()
        elif choice == "5":
            print("\n🍿 Thank you for using Movie Ticket Booking System! Have a great day.\n")
            break
        else:
            print("\n⚠️ Invalid choice. Please enter a number between 1 and 5.")
            input("Press Enter to continue...")

if __name__ == "__main__":
    main()
