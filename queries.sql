-- Q1 Active courts ordered by price per hour descending, then id ascending
SELECT id, name, sport, price_per_hour
FROM courts
WHERE is_active = 1
ORDER BY price_per_hour DESC, id ASC;

-- Q2 Booked bookings on 2026-12-12 with court and customer names
SELECT b.id, c.name AS court_name, u.name AS customer_name, b.start_hour, b.hours
FROM bookings AS b
JOIN courts AS c ON c.id = b.court_id
JOIN users AS u ON u.id = b.user_id
WHERE b.play_date = '2026-12-12' AND b.status = 'booked'
ORDER BY b.court_id ASC, b.start_hour ASC;

-- Q3 Every active court with its booked bookings count and revenue (highest revenue first)
SELECT c.name AS court_name, COUNT(b.id) AS bookings_count, COALESCE(SUM(b.amount), 0) AS revenue
FROM courts AS c
LEFT JOIN bookings AS b ON b.court_id = c.id AND b.status = 'booked'
WHERE c.is_active = 1
GROUP BY c.id, c.name
ORDER BY revenue DESC, c.id ASC;

-- Q4 Customers with booked bookings, ordered by total spent descending
SELECT u.name AS customer_name, COUNT(b.id) AS bookings_count, SUM(b.amount) AS total_spent
FROM users AS u
JOIN bookings AS b ON b.user_id = u.id AND b.status = 'booked'
WHERE u.role = 'customer'
GROUP BY u.id, u.name
ORDER BY total_spent DESC, u.id ASC;

-- Q5 Booked bookings on court 1 on 2026-12-12 overlapping 19:00-21:00
SELECT b.id, b.start_hour, b.hours
FROM bookings AS b
WHERE b.court_id = 1
  AND b.play_date = '2026-12-12'
  AND b.status = 'booked'
  AND b.start_hour < 21
  AND b.start_hour + b.hours > 19
ORDER BY b.start_hour ASC, b.id ASC;
