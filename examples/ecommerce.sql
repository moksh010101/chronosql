CREATE TABLE customers (id INT PRIMARY KEY AUTO_INCREMENT, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL);
CREATE TABLE orders (id INT PRIMARY KEY AUTO_INCREMENT, customer_id INT NOT NULL, total REAL NOT NULL);
CREATE INDEX idx_orders_customer ON orders (customer_id);
INSERT INTO customers (email, name) VALUES ('ada@example.com', 'Ada'), ('grace@example.com', 'Grace');
INSERT INTO orders (customer_id, total) VALUES (1, 120.50), (1, 79.50), (2, 45.00);
SELECT c.name, COUNT(o.id) AS orders, SUM(o.total) AS spend
FROM customers c LEFT JOIN orders o ON c.id = o.customer_id
GROUP BY c.name
ORDER BY spend DESC;
