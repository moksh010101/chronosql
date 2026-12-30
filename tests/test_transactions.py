import unittest
from chronosql.database import Database


class TransactionTests(unittest.TestCase):
    def test_commit_rollback_and_savepoints(self) -> None:
        db = Database()
        db.execute("CREATE TABLE acc (id INT PRIMARY KEY, bal INT)")
        db.execute("INSERT INTO acc VALUES (1, 100)")
        db.execute("BEGIN")
        db.execute("UPDATE acc SET bal = 50 WHERE id = 1")
        db.execute("SAVEPOINT sp1")
        db.execute("UPDATE acc SET bal = 0 WHERE id = 1")
        db.execute("ROLLBACK TO SAVEPOINT sp1")
        db.execute("COMMIT")
        self.assertEqual(db.execute("SELECT bal FROM acc WHERE id = 1").rows[0][0], 50)

        db.execute("BEGIN")
        db.execute("DELETE FROM acc WHERE id = 1")
        db.execute("ROLLBACK")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM acc").rows[0][0], 1)
