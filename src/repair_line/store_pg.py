"""PostgreSQL: customers, visits, technicians, waiting list, key presses, schedule."""

import json
from datetime import date, timedelta

import psycopg
from psycopg.rows import dict_row

from . import settings


def tomorrow() -> date:
    return date.today() + timedelta(days=1)


class Bookings:
    def __init__(self, url: str = settings.POSTGRES_URL):
        self.url = url

    def _connect(self):
        return psycopg.connect(self.url, row_factory=dict_row)

    def _all(self, sql: str, args=()) -> list[dict]:
        with self._connect() as c:
            return c.execute(sql, args).fetchall()

    def _run(self, sql: str, args=()) -> None:
        with self._connect() as c:
            c.execute(sql, args)

    # --- setup ---------------------------------------------------------------

    def seed(self, day: date | None = None) -> None:
        """Empty tables, then the mock data for tomorrow."""
        day = day or tomorrow()
        mock = json.loads((settings.ROOT / "data/mock.json").read_text())
        with self._connect() as c:
            c.execute((settings.ROOT / "sql/schema.sql").read_text())
            for t in mock["technicians"]:
                c.execute("INSERT INTO technicians VALUES (%s, %s)", (t["id"], t["name"]))
            people = mock["visits"] + mock["waiting_list"]
            for n, p in enumerate(people, start=1):
                c.execute(
                    "INSERT INTO customers (id, name, phone, language) VALUES (%s, %s, %s, %s)",
                    (f"C{n:02}", p["customer"], f"+91 00000 000{n:02}", p["language"]),
                )
                p["customer_id"] = f"C{n:02}"
            for v in mock["visits"]:
                c.execute(
                    "INSERT INTO visits (id, customer_id, visit_date, appliance)"
                    " VALUES (%s, %s, %s, %s)",
                    (v["id"], v["customer_id"], day, v["appliance"]),
                )
                c.execute(
                    "INSERT INTO schedule (technician_id, visit_date, slot, visit_id)"
                    " VALUES (%s, %s, %s, %s)",
                    (v["technician"], day, v["slot"], v["id"]),
                )
            for w in mock["waiting_list"]:
                c.execute(
                    "INSERT INTO waiting_list (id, customer_id, appliance, problem, landmark,"
                    " preferred_slots, waiting_since) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (w["id"], w["customer_id"], w["appliance"], w["problem"], w["landmark"],
                     w["preferred_slots"], w["waiting_since"]),
                )

    # --- reading -------------------------------------------------------------

    def visits(self, day: date) -> list[dict]:
        return self._all(
            "SELECT v.id, v.appliance, v.status, c.id AS customer_id, c.name AS customer,"
            " c.phone, c.language, c.do_not_call, s.slot, s.technician_id"
            " FROM visits v JOIN customers c ON c.id = v.customer_id"
            " LEFT JOIN schedule s ON s.visit_id = v.id"
            " WHERE v.visit_date = %s ORDER BY v.id",
            (day,),
        )

    def schedule(self, day: date) -> list[dict]:
        sql = (settings.ROOT / "sql/schedule_by_technician.sql").read_text()
        return self._all(sql, {"day": day})

    def free_places(self, day: date) -> list[dict]:
        """Every technician and slot that nobody has booked."""
        return self._all(
            "SELECT t.id AS technician_id, x.slot FROM technicians t"
            " CROSS JOIN unnest(%s::text[]) AS x (slot)"
            " LEFT JOIN schedule s ON s.technician_id = t.id AND s.slot = x.slot"
            " AND s.visit_date = %s WHERE s.visit_id IS NULL ORDER BY x.slot, t.id",
            (list(settings.SLOTS), day),
        )

    def free_slots(self, day: date) -> list[str]:
        return sorted({p["slot"] for p in self.free_places(day)})

    def waiting(self) -> list[dict]:
        return self._all(
            "SELECT w.*, c.name AS customer FROM waiting_list w"
            " JOIN customers c ON c.id = w.customer_id"
            " WHERE w.visit_id IS NULL AND NOT c.do_not_call ORDER BY w.waiting_since"
        )

    def responses(self, run_id: str) -> list[dict]:
        return self._all(
            "SELECT visit_id, attempt, key_pressed, result FROM call_responses"
            " WHERE run_id = %s ORDER BY id",
            (run_id,),
        )

    # --- writing -------------------------------------------------------------

    def save_response(self, run_id, visit_id, attempt, key, result) -> None:
        self._run(
            "INSERT INTO call_responses (run_id, visit_id, attempt, key_pressed, result)"
            " VALUES (%s, %s, %s, %s, %s)",
            (run_id, visit_id, attempt, key, result),
        )

    def save_visit(self, visit_id, status, problem=None, landmark=None) -> None:
        self._run(
            "UPDATE visits SET status = %s, problem = COALESCE(%s, problem),"
            " landmark = COALESCE(%s, landmark) WHERE id = %s",
            (status, problem, landmark, visit_id),
        )

    def set_reason(self, visit_id, reason) -> None:
        self._run("UPDATE schedule SET reason = %s WHERE visit_id = %s", (reason, visit_id))

    def stop_calling(self, customer_id) -> None:
        self._run("UPDATE customers SET do_not_call = true WHERE id = %s", (customer_id,))

    def release(self, visit_id) -> None:
        self._run("DELETE FROM schedule WHERE visit_id = %s", (visit_id,))

    def move(self, visit_id, day, slot) -> bool:
        """Move a visit to another slot. False if every technician is taken.

        There is no "check first, then write". The write itself is the check: if somebody
        else was faster, the UNIQUE constraint refuses the row and the next technician is tried.
        """
        for t in self._all("SELECT id FROM technicians ORDER BY id"):
            try:
                self._run(
                    "UPDATE schedule SET technician_id = %s, slot = %s"
                    " WHERE visit_id = %s AND visit_date = %s",
                    (t["id"], slot, visit_id, day),
                )
                return True
            except psycopg.errors.UniqueViolation:
                continue
        return False

    def give_to_waiting(self, waiting: dict, place: dict, day: date, reason: str) -> bool:
        """Turn a waiting customer into a visit. All or nothing, in one transaction."""
        visit_id = f"V-{waiting['id']}"
        try:
            with self._connect() as c:
                c.execute(
                    "INSERT INTO visits (id, customer_id, visit_date, appliance, problem,"
                    " landmark, status) VALUES (%s, %s, %s, %s, %s, %s, 'offered')",
                    (visit_id, waiting["customer_id"], day, waiting["appliance"],
                     waiting["problem"], waiting["landmark"]),
                )
                c.execute(
                    "INSERT INTO schedule (technician_id, visit_date, slot, visit_id, reason)"
                    " VALUES (%s, %s, %s, %s, %s)",
                    (place["technician_id"], day, place["slot"], visit_id, reason),
                )
                c.execute(
                    "UPDATE waiting_list SET visit_id = %s WHERE id = %s",
                    (visit_id, waiting["id"]),
                )
            return True
        except psycopg.errors.UniqueViolation:
            return False
