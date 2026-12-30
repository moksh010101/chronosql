CREATE TABLE events (id INT PRIMARY KEY AUTO_INCREMENT, category TEXT, amount REAL, ts TEXT);
INSERT INTO events (category, amount, ts) VALUES ('sale', 50.0, '2026-06-01'), ('sale', 80.0, '2026-06-02'), ('refund', 20.0, '2026-06-02');
SELECT category, COUNT(*) AS cnt, AVG(amount) AS avg_amt, SUM(amount) AS total
FROM events
GROUP BY category
ORDER BY total DESC;
