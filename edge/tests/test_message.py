import os
import sys
import http.client
import logging
import logging.handlers
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import main  # noqa: E402


class BuildMessageTest(unittest.TestCase):
    def test_only_allowed_fields_are_sent(self):
        msg = main.build_message(
            structure_id="s-1",
            seq=1,
            ts=1.5,
            hi=0.9,
            model_version="v1",
            features={"rms": 1.0},
            sample={"ts": 1.5, "accel_g": 0.1},
        )
        self.assertEqual(set(msg), {"structure_id", "seq", "ts", "hi", "model_version"})
        self.assertEqual(msg["hi"], 0.9)

    def test_values_pass_through_unchanged(self):
        values = {
            "structure_id": "s-1",
            "seq": 7,
            "ts": 1.5,
            "hi": 0.9,
            "model_version": "v1",
        }
        self.assertEqual(main.build_message(**values), values)

    def test_missing_allowed_field_raises(self):
        with self.assertRaises(KeyError):
            main.build_message(structure_id="s-1", seq=1, ts=1.5, model_version="v1")


class FakeDB:
    """Stands in for the MariaDB queue table: rows kept in seq order."""

    def __init__(self):
        self.rows = []
        self.next_seq = 1

    def ping(self):
        pass

    def cursor(self):
        return FakeCursor(self)


class FakeCursor:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, args=()):
        verb = sql.split()[0]
        if verb == "INSERT":
            structure_id, ts, hi, model_version = args
            self.lastrowid = self.db.next_seq
            self.db.next_seq += 1
            self.db.rows.append({"seq": self.lastrowid, "structure_id": structure_id,
                                 "ts": ts, "hi": hi, "model_version": model_version})
        elif sql.startswith("SELECT COUNT(*) AS n"):
            self.row = {"n": len(self.db.rows)}
        elif verb == "SELECT":
            self.row = dict(self.db.rows[0]) if self.db.rows else None
        elif verb == "DELETE":
            self.db.rows = [r for r in self.db.rows if r["seq"] != args[0]]

    def fetchone(self):
        return self.row


def fake_db_with(*his):
    db = FakeDB()
    for hi in his:
        main.save(db, structure_id="s-1", ts=float(hi), hi=hi, model_version="v1")
    return db


def schema2(rul):
    return b'{"schema": 2, "structure": "s-1", "ref": 1, "prognosis": {"rul": ' + rul + b"}}"


def logged(method):
    """The one line written through this mocked log method."""
    method.assert_called_once()
    fmt, *args = method.call_args.args
    return fmt % tuple(args)


class StopLoop(BaseException):
    pass


@mock.patch.object(main, "log")  # keep test lines out of the real edge.log
class MainLoopTest(unittest.TestCase):
    def run_main(self, db):
        samples = [{"ts": 1.0, "accel_g": 0.1}, {"ts": 2.0, "accel_g": 0.2}]
        with mock.patch.object(main, "WINDOW", 2), mock.patch.object(
            main.sensor, "stream", return_value=iter(samples)
        ), mock.patch.object(
            main.transform, "features", return_value=[0.3, 0.4]
        ), mock.patch.object(
            main, "HealthModel"
        ) as model_cls, mock.patch.object(
            main, "connect_db", return_value=db
        ), mock.patch.object(
            main.threading, "Thread"
        ), mock.patch.object(
            main, "send", side_effect=AssertionError("measuring must not send")
        ):
            model_cls.return_value.predict.return_value = 0.5
            model_cls.return_value.version = "v9"
            main.main()

    def test_main_saves_each_hi_without_sending(self, _log):
        db = FakeDB()
        self.run_main(db)
        self.assertEqual(
            db.rows,
            [{"seq": 1, "structure_id": main.STRUCTURE_ID, "ts": 2.0, "hi": 0.5, "model_version": "v9"}],
        )

    def test_main_keeps_measuring_when_save_fails(self, log):
        db = FakeDB()
        with mock.patch.object(main, "save", side_effect=main.pymysql.MySQLError("db down")):
            self.run_main(db)  # returns normally: the error did not stop the loop
        log.error.assert_called()

    def test_raw_samples_are_not_logged(self, log):
        self.run_main(FakeDB())
        self.assertNotIn("accel_g", str(log.mock_calls))


class LogFileTest(unittest.TestCase):
    def test_edge_log_has_a_maximum_size(self):
        handlers = [h for h in logging.getLogger().handlers
                    if isinstance(h, logging.handlers.RotatingFileHandler)]
        self.assertEqual(len(handlers), 1)
        self.assertGreater(handlers[0].maxBytes, 0)
        self.assertGreater(handlers[0].backupCount, 0)  # with 0 backups Python never rotates


@mock.patch.object(main, "log")
class SendOldestTest(unittest.TestCase):
    def test_confirmed_message_is_deleted_oldest_first(self, _log):
        db = fake_db_with(0.1, 0.2)
        reply = b'{"structure_id": "s-1", "seq": 1, "rul_hours": 3.0}'
        with mock.patch.object(main, "send", return_value=reply) as send:
            self.assertTrue(main.send_oldest(db))
        self.assertEqual(send.call_args.args[0]["seq"], 1)
        self.assertEqual([r["seq"] for r in db.rows], [2])

    def test_failed_send_keeps_row_and_resends_same_message(self, log):
        db = fake_db_with(0.1)
        with mock.patch.object(main, "send", side_effect=[urllib.error.URLError("down"), b"{}"]) as send:
            self.assertFalse(main.send_oldest(db))
            self.assertEqual(len(db.rows), 1)
            log.warning.assert_called()
            self.assertTrue(main.send_oldest(db))
        first, second = (c.args[0] for c in send.call_args_list)
        self.assertEqual(first, second)
        self.assertEqual(first["seq"], 1)
        self.assertEqual(db.rows, [])

    def test_timeout_keeps_row(self, _log):
        db = fake_db_with(0.1)
        with mock.patch.object(main, "send", side_effect=TimeoutError("timed out")):
            self.assertFalse(main.send_oldest(db))
        self.assertEqual(len(db.rows), 1)

    def test_cloud_dying_mid_reply_keeps_row(self, log):
        db = fake_db_with(0.1)
        with mock.patch.object(main, "send", side_effect=http.client.IncompleteRead(b"")):
            self.assertFalse(main.send_oldest(db))
        self.assertEqual(len(db.rows), 1)
        log.warning.assert_called()

    def confirm_with(self, reply):
        """Send one saved HI, answered with this reply; the row must always be deleted."""
        db = fake_db_with(0.5)
        with mock.patch.object(main, "send", return_value=reply):
            self.assertTrue(main.send_oldest(db))
        self.assertEqual(db.rows, [])

    def test_known_replies_log_the_rul(self, log):
        cases = [
            (b'{"structure_id": "s-1", "seq": 1, "rul_hours": 3.0}', "RUL 3.0 h"),
            (b'{"structure_id": "s-1", "seq": 1, "rul_hours": NaN}', "RUL nan h"),
            (schema2(b'{"value": 3.0, "unit": "h", "p10": 2.4, "p90": 3.75}'), "RUL 3.0 h (p10 2.4, p90 3.75)"),
            (schema2(b'{"value": NaN, "unit": "h", "p10": NaN, "p90": NaN}'), "RUL nan h (p10 nan, p90 nan)"),
            (schema2(b'{"value": 3.0, "unit": "h"}'), "RUL 3.0 h"),
            (schema2(b'{"value": 3.0, "unit": "h", "p10": "low", "p90": 3.75}'), "RUL 3.0 h"),
        ]
        for reply, expected in cases:
            with self.subTest(reply=reply):
                log.reset_mock()
                self.confirm_with(reply)
                log.warning.assert_not_called()
                self.assertEqual(logged(log.info), "seq=1 hi=0.500 -> " + expected)

    def test_unknown_replies_log_a_warning(self, log):
        replies = [
            b"not json",
            b"\xff\xfe\xfa",
            b"[1, 2]",
            b"null",
            b"{}",
            b'{"rul_hours": null}',
            b'{"rul_hours": "3.0"}',
            b'{"rul_hours": true}',
            b'{"schema": 2, "prognosis": 3.0}',
            schema2(b"3.0"),
            schema2(b'{"unit": "h"}'),
            schema2(b'{"value": null, "unit": "h"}'),
            schema2(b'{"value": "3.0", "unit": "h"}'),
            schema2(b'{"value": true, "unit": "h"}'),
            schema2(b'{"value": 3.0, "unit": "d"}'),
            schema2(b'{"value": 3.0}'),
        ]
        for reply in replies:
            with self.subTest(reply=reply):
                log.reset_mock()
                self.confirm_with(reply)
                log.info.assert_not_called()
                self.assertIn("seq=1 ", logged(log.warning))
                self.assertIn(repr(reply), logged(log.warning))

    def test_long_unknown_reply_is_shortened_in_the_log(self, log):
        self.confirm_with(b"x" * 5000)
        self.assertIn("xxx", logged(log.warning))
        self.assertLess(len(logged(log.warning)), 300)

    def test_deeply_nested_reply_logs_a_warning(self, log):
        self.confirm_with(b"[" * 200_000)  # too deep for the JSON parser: RecursionError
        self.assertIn("reply format not recognised", logged(log.warning))

    def test_empty_queue_sends_nothing(self, _log):
        with mock.patch.object(main, "send") as send:
            self.assertFalse(main.send_oldest(FakeDB()))
        send.assert_not_called()


@mock.patch.object(main, "log")
class SenderTest(unittest.TestCase):
    def test_pauses_after_failure_and_survives_errors(self, log):
        with mock.patch.object(main, "send_oldest", side_effect=RuntimeError("db hiccup")), mock.patch.object(
            main.time, "sleep", side_effect=StopLoop
        ) as sleep:
            with self.assertRaises(StopLoop):
                main.sender(FakeDB())
        sleep.assert_called_once_with(main.RETRY_PAUSE)
        log.exception.assert_called()


class ConnectDbTest(unittest.TestCase):
    def test_db_calls_have_short_timeouts(self):
        with mock.patch.object(main.pymysql, "connect") as connect:
            main.connect_db()
        kwargs = connect.call_args.kwargs
        self.assertEqual((kwargs["connect_timeout"], kwargs["read_timeout"], kwargs["write_timeout"]), (1, 1, 1))


class EnsureConnectedTest(unittest.TestCase):
    def test_live_connection_is_kept(self):
        db = mock.Mock()
        main.ensure_connected(db)
        db.ping.assert_called_once_with()  # ping(reconnect=True) is deprecated
        db.connect.assert_not_called()

    def test_dead_connection_is_reopened(self):
        db = mock.Mock()
        db.ping.side_effect = main.pymysql.err.Error("Already closed")
        main.ensure_connected(db)
        db.connect.assert_called_once_with()


class SendTest(unittest.TestCase):
    def test_request_has_timeout(self):
        with mock.patch.object(main.urllib.request, "urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"{}"
            self.assertEqual(main.send({"seq": 1}), b"{}")
        self.assertEqual(urlopen.call_args.kwargs["timeout"], main.SEND_TIMEOUT)


if __name__ == "__main__":
    unittest.main()
