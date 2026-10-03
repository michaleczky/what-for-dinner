#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Karbantartó szkriptek tesztjei: renumber.py és move_case.py.

Futtatás:
    /usr/bin/python3 -m unittest test_karbantarto -v
"""

import contextlib
import io
import os
import sys
import unittest
from unittest import mock

from testcommon import TestCaseWithTempDb


class TestRenumberScript(TestCaseWithTempDb):
    """renumber.py karbantartó szkript: előnézet és végrehajtás."""

    def db_ut(self):
        return os.path.join(self._tmpdir.name, "test.db")

    def test_elonezet_nem_valtoztat(self):
        """--yes nélkül a szkript csak kilistázza a változásokat."""
        self.insert_case(2025, "2025-03-10", ["Alfa"])
        self.insert_case(2025, "2025-01-05", ["Beta"])
        import renumber
        kimenet = io.StringIO()
        with mock.patch.object(sys, "argv",
                               ["renumber.py", "2025", "--db",
                                self.db_ut()]), \
             contextlib.redirect_stdout(kimenet):
            renumber.main()
        self.assertIn("Előnézet", kimenet.getvalue())
        self.assertEqual(sorted(self.sorszamok().values()), [1, 2])

    def test_yes_atszamoz_es_mentest_keszit(self):
        """--yes hatására az újrászámozás lefut, és a futtatás előtt
        mentésfájl keletkezik."""
        egy = self.insert_case(2025, "2025-03-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-01-05", ["Beta"])
        import renumber
        kimenet = io.StringIO()
        with mock.patch.object(sys, "argv",
                               ["renumber.py", "2025", "--db",
                                self.db_ut(), "--yes"]), \
             contextlib.redirect_stdout(kimenet):
            renumber.main()
        self.assertEqual(self.sorszamok(), {egy: 2, ketto: 1})
        self.assertIn("Mentés:", kimenet.getvalue())
        mentesek = [n for n in os.listdir(self._tmpdir.name)
                    if n.startswith("ugyek-backup-")]
        self.assertEqual(len(mentesek), 1)

    def test_ures_ev_hibauzenettel_kilep(self):
        """Ügy nélküli évnél a szkript hibaüzenettel kilép, és nem
        készít mentést sem."""
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        import renumber
        with mock.patch.object(sys, "argv",
                               ["renumber.py", "2023", "--db",
                                self.db_ut(), "--yes"]):
            with self.assertRaises(SystemExit) as ctx:
                renumber.main()
        self.assertIn("Nincs ügy", str(ctx.exception))
        self.assertEqual([n for n in os.listdir(self._tmpdir.name)
                          if n.startswith("ugyek-backup-")], [])


class TestMoveScript(TestCaseWithTempDb):
    """move_case.py karbantartó szkript: előnézet és végrehajtás."""

    def db_ut(self):
        return os.path.join(self._tmpdir.name, "test.db")

    def test_elonezet_nem_valtoztat(self):
        """--yes nélkül a szkript csak kilistázza a változtatást."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        import move_case
        kimenet = io.StringIO()
        with mock.patch.object(sys, "argv",
                               ["move_case.py", "2025/1", "2026-01-15",
                                "--db", self.db_ut()]), \
             contextlib.redirect_stdout(kimenet):
            move_case.main()
        self.assertIn("Előnézet", kimenet.getvalue())
        self.assertIn("2025/1 → 2026/1", kimenet.getvalue())
        self.assertEqual(self.sorszamok(), {egy: 1})

    def test_yes_athekelyez_es_mentest_keszit(self):
        """--yes hatására az áthelyezés lefut, és a futtatás előtt
        mentésfájl keletkezik."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        import move_case
        kimenet = io.StringIO()
        with mock.patch.object(sys, "argv",
                               ["move_case.py", "2025/1", "2026-01-15",
                                "--db", self.db_ut(), "--yes"]), \
             contextlib.redirect_stdout(kimenet):
            move_case.main()
        row = self.conn.execute(
            "SELECT ev, sorszam, megbizas_datum FROM ugy WHERE id = ?",
            (egy,)).fetchone()
        self.assertEqual((row["ev"], row["sorszam"],
                          row["megbizas_datum"]), (2026, 1, "2026-01-15"))
        self.assertIn("Mentés:", kimenet.getvalue())
        mentesek = [n for n in os.listdir(self._tmpdir.name)
                    if n.startswith("ugyek-backup-")]
        self.assertEqual(len(mentesek), 1)

    def test_hibas_ugyszam_es_ugyanaz_az_ev_hibaval_kilep(self):
        """Nem létező ügyszámra és ugyanabba az évbe hibával lép ki,
        mentést sem készít."""
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        import move_case
        for argv in (["move_case.py", "2025/9", "2026-01-15", "--db",
                      self.db_ut(), "--yes"],
                     ["move_case.py", "2025/1", "2025-06-01", "--db",
                      self.db_ut(), "--yes"]):
            with mock.patch.object(sys, "argv", argv):
                with self.assertRaises(SystemExit) as ctx:
                    move_case.main()
            self.assertIn("Hiba:", str(ctx.exception))
        self.assertEqual([n for n in os.listdir(self._tmpdir.name)
                          if n.startswith("ugyek-backup-")], [])


if __name__ == "__main__":
    unittest.main()
