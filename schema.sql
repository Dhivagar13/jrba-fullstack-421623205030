DROP TABLE IF EXISTS bookings;
DROP TABLE IF EXISTS courts;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (typeof(name) = 'text'),
    email TEXT NOT NULL UNIQUE CHECK (typeof(email) = 'text'),
    password_hash TEXT NOT NULL CHECK (typeof(password_hash) = 'text'),
    role TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'staff'))
);

CREATE TABLE courts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE CHECK (typeof(name) = 'text'),
    sport TEXT NOT NULL CHECK (sport IN ('Football', 'Badminton', 'Cricket')),
    price_per_hour INTEGER NOT NULL CHECK (typeof(price_per_hour) = 'integer' AND price_per_hour > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (typeof(is_active) = 'integer' AND is_active IN (0, 1))
);

CREATE TABLE bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL CHECK (typeof(user_id) = 'integer'),
    court_id INTEGER NOT NULL CHECK (typeof(court_id) = 'integer'),
    play_date TEXT NOT NULL CHECK (typeof(play_date) = 'text'),
    start_hour INTEGER NOT NULL CHECK (typeof(start_hour) = 'integer' AND start_hour BETWEEN 6 AND 21),
    hours INTEGER NOT NULL CHECK (typeof(hours) = 'integer' AND hours BETWEEN 1 AND 3),
    amount INTEGER NOT NULL CHECK (typeof(amount) = 'integer' AND amount > 0),
    status TEXT NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'cancelled')),
    CHECK (start_hour + hours <= 22),
    FOREIGN KEY (user_id) REFERENCES users (id),
    FOREIGN KEY (court_id) REFERENCES courts (id)
);
