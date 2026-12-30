CREATE TABLE users (id INT PRIMARY KEY AUTO_INCREMENT, username TEXT UNIQUE NOT NULL);
INSERT INTO users (username) VALUES ('alice'), ('bob');
BEGIN;
ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'member';
UPDATE users SET role = 'admin' WHERE username = 'alice';
COMMIT;
SELECT * FROM users ORDER BY id;
