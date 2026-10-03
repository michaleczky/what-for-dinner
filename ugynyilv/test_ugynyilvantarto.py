#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tesztek az ügynyilvántartó alkalmazáshoz.

Futtatás:
    /usr/bin/python3 -m unittest test_ugynyilvantarto -v

Az adatbázis-tesztek mindig lefutnak; a GUI-tesztek csak akkor, ha van
kijelző (DISPLAY) és elérhető a tkinter. A párbeszédablakokat (messagebox)
stub válaszokkal helyettesítjük, így a teszt nem blokkol.

Minden teszt ideiglenes adatbázist használ, a valós ugyek.db-t nem érinti.
"""

import contextlib
import io
import os
import sqlite3
import sys
import tempfile
import tkinter as tk
import unittest
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402
import database  # noqa: E402
import gui  # noqa: E402
from app import CaseManagerApp  # noqa: E402
from database import CaseRepository, connect, parse_date  # noqa: E402


class TestCaseWithTempDb(unittest.TestCase):
    """Közös segédek: ideiglenes adatbázis + repository + tesztügyek."""

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.conn = connect(os.path.join(self._tmpdir.name, "test.db"))
        self.repo = CaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()
        self._tmpdir.cleanup()

    def insert_case(self, ev, datum, kliensek, kockazat="", perszam="",
                    megjegyzes="", jub=False, ugytipus="",
                    tenyleges_tulajdonos="ugyanaz", kkozszereplo="nem",
                    irattar_hely=""):
        """Ügy felvétele a repozitóriumon keresztül."""
        return self.repo.save_case(None, {
            "datum": parse_date(datum),
            "clients": kliensek,
            "kockazat": kockazat,
            "perszam": perszam,
            "megjegyzes": megjegyzes,
            "jub": jub,
            "ugytipus": ugytipus,
            "tenyleges_tulajdonos": tenyleges_tulajdonos,
            "kkozszereplo": kkozszereplo,
            "irattar_hely": irattar_hely,
        })

    def clients_of(self, case_id):
        return sorted(r["nev"] for r in self.conn.execute(
            "SELECT nev FROM ugyfel WHERE ugy_id = ?", (case_id,)))

    def sorszamok(self):
        """Az ügyazonosítók jelenlegi sorszámait adja vissza."""
        return {r["id"]: r["sorszam"] for r in self.conn.execute(
            "SELECT id, sorszam FROM ugy")}


class TestDatabase(TestCaseWithTempDb):
    """Adatréteg: séma, ügyszámozás, perzisztencia."""

    def test_tablak_letrejonnek(self):
        tablak = {r["name"] for r in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue({"ugy", "ugyfel", "evi_sorszamlap"} <= tablak)

    def test_ugyszam_evenkent_ujrakezdodik(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2025, "2025-03-15", ["Beta"])
        self.insert_case(2026, "2026-01-05", ["Gamma"])
        ugyszamok = [f"{r['ev']}/{r['sorszam']}" for r in self.conn.execute(
            "SELECT ev, sorszam FROM ugy ORDER BY ev, sorszam")]
        self.assertEqual(ugyszamok, ["2025/1", "2025/2", "2026/1"])

    def test_torolt_sorszam_nem_ujrahasznosul(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2025, "2025-02-01", ["Beta"])
        self.repo.delete_case(case_id)
        self.assertEqual(self.repo.next_case_number(2025), 3)

    def test_irattar_hely_uj_ugynel_es_listaban(self):
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"], irattar_hely="Polc 3")
        row, _clients = self.repo.get_case(case_id)
        self.assertEqual(row["irattar_hely"], "Polc 3")
        self.assertEqual(self.repo.list_cases()[0]["irattar_hely"], "Polc 3")

    def test_save_case_frissites_megorzi_az_ugyszamot(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"],
                                   kockazat="alacsony")
        self.repo.save_case(case_id, {
            "datum": date(2025, 5, 20), "clients": ["Alfa", "Beta"],
            "kockazat": "magas", "perszam": "P.2025.1.", "megjegyzes": "x",
            "jub": True, "ugytipus": "Peres eljárás",
            "tenyleges_tulajdonos": "Alfa társtulajdonosa",
            "kkozszereplo": "igen", "irattar_hely": "Polc 3",
        })
        row, clients = self.repo.get_case(case_id)
        self.assertEqual(f"{row['ev']}/{row['sorszam']}", "2025/1")
        self.assertEqual(row["megbizas_datum"], "2025-05-20")
        self.assertEqual(row["kockazat"], "magas")
        self.assertTrue(row["jub"])
        self.assertEqual(row["ugytipus"], "Peres eljárás")
        self.assertEqual(row["tenyleges_tulajdonos"], "Alfa társtulajdonosa")
        self.assertEqual(row["kkozszereplo"], "igen")
        self.assertEqual(row["irattar_hely"], "Polc 3")
        self.assertEqual(clients, ["Alfa", "Beta"])

    def test_ugyfelek_megmaradnak_logikai_torles_eseten(self):
        """A törölt ügy ügyféllistája megmarad, hogy visszaállítható legyen."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa", "Beta"])
        self.repo.delete_case(case_id)
        self.assertEqual(self.clients_of(case_id), ["Alfa", "Beta"])

    def test_logikai_torles_es_visszaallitas(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa", "Beta"])
        self.repo.delete_case(case_id)
        self.assertEqual([r["id"] for r in self.repo.list_cases()], [])
        self.assertEqual(
            [r["id"] for r in self.repo.list_deleted()], [case_id])
        self.repo.restore_case(case_id)
        self.assertEqual(
            [r["id"] for r in self.repo.list_cases()], [case_id])
        self.assertEqual([r["id"] for r in self.repo.list_deleted()], [])
        row, clients = self.repo.get_case(case_id)
        self.assertEqual(f"{row['ev']}/{row['sorszam']}", "2025/1")
        self.assertEqual(clients, ["Alfa", "Beta"])

    def test_backup_teljes_masolatot_keszit(self):
        """A mentés olvasható, teljes adatbázis-másolat."""
        self.insert_case(2025, "2025-01-10", ["Alfa", "Beta"],
                         kockazat="magas", perszam="P.2025.1.")
        torolt = self.insert_case(2025, "2025-02-01", ["Gamma"])
        self.repo.delete_case(torolt)
        path = os.path.join(self._tmpdir.name, "backup.db")
        self.repo.backup_to(path)
        self.assertTrue(os.path.exists(path))
        masolat = connect(path)
        self.addCleanup(masolat.close)
        repo2 = CaseRepository(masolat)
        rows = repo2.list_cases()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ugyfelek"], "Alfa; Beta")
        self.assertEqual(rows[0]["kockazat"], "magas")
        # a logikailag torolt ugy is a mentesben van
        self.assertEqual(len(repo2.list_deleted()), 1)

    def test_list_cases_ev_szuro(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        harom = self.insert_case(2026, "2026-01-05", ["Gamma"])
        self.assertEqual([r["id"] for r in self.repo.list_cases(ev=2025)],
                         [ketto, egy])
        self.assertEqual([r["id"] for r in self.repo.list_cases(ev=2026)],
                         [harom])
        self.assertEqual(self.repo.list_cases(ev=2023), [])

    def test_list_cases_kereses(self):
        self.insert_case(2025, "2025-01-10", ["Nagy Bela"])
        self.insert_case(2025, "2025-02-01", ["Teszt Kft."],
                         megjegyzes="kulcsszo a megjegyzesben")
        harom = self.insert_case(2026, "2026-01-05", ["Gamma"],
                                  perszam="P.2026.77./2026")
        negy = self.insert_case(2026, "2026-02-05", ["Kovács Anna"])
        self.assertEqual(
            [r["ugyfelek"] for r in self.repo.list_cases(keres="nagy")],
            ["Nagy Bela"])  # kis/nagybetű-mentes keresés
        self.assertEqual(
            [r["id"] for r in self.repo.list_cases(keres="kulcsszo")],
            [2])
        self.assertEqual(
            [r["id"] for r in self.repo.list_cases(keres="77.")],
            [harom])
        self.assertEqual(
            [r["id"] for r in self.repo.list_cases(keres="kovacs")],
            [negy])  # ékezet-mentes keresés: "kovacs" -> "Kovács"
        self.assertEqual(self.repo.list_cases(keres="nincsilyen"), [])

    def test_list_cases_ev_es_kereses_egyutt(self):
        self.insert_case(2025, "2025-01-10", ["Nagy Bela"])
        self.insert_case(2026, "2026-01-05", ["Nagy Bela"])
        self.assertEqual(
            [r["id"] for r in self.repo.list_cases(ev=2026, keres="Nagy")],
            [2])
        self.assertEqual(
            self.repo.list_cases(ev=2025, keres="nemtalal"), [])

    def test_list_years(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2026, "2026-01-05", ["Beta"])
        self.insert_case(2026, "2026-02-05", ["Gamma"])
        self.assertEqual(self.repo.list_years(), [2026, 2025])

    def test_list_client_names_duplikatum_nelkul(self):
        """Az ügyfélnevek egyszer, ábécérendben; a Lomtárban lévő
        ügyek ügyfelei is javaslatforrásként szolgálnak."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        self.insert_case(2025, "2025-02-01", ["Kovács Anna"])
        torolt = self.insert_case(2026, "2026-01-05", ["Teszt Kft."])
        self.repo.delete_case(torolt)
        self.assertEqual(self.repo.list_client_names(),
                         ["Kovács Anna", "Nagy Béla", "Teszt Kft."])

    def test_regi_adatbazis_migracioja(self):
        """A logikai törlés oszlopai nélküli régi séma automatikusan
        bővül, és a meglévő ügyek aktívként jelennek meg."""
        import sqlite3 as sq
        old_path = os.path.join(self._tmpdir.name, "regi.db")
        conn = sq.connect(old_path)
        conn.execute("CREATE TABLE ugy (id INTEGER PRIMARY KEY"
                    " AUTOINCREMENT, ev INTEGER, sorszam INTEGER,"
                    " megbizas_datum TEXT, kockazat TEXT DEFAULT '',"
                    " perszam TEXT DEFAULT '', megjegyzes TEXT DEFAULT '')")
        conn.execute("INSERT INTO ugy (ev, sorszam, megbizas_datum)"
                     " VALUES (2024, 1, '2024-05-01')")
        conn.commit()
        conn.close()

        migrated = connect(old_path)
        self.addCleanup(migrated.close)
        repo = CaseRepository(migrated)
        self.assertEqual(len(repo.list_cases()), 1)
        self.assertEqual(repo.list_deleted(), [])
        # A JÜB oszlop is pótlódik, a meglévő ügyek hamis értéket kapnak.
        row, _ = repo.get_case(1)
        self.assertFalse(row["jub"])
        # Az ügytípus oszlop ugyanígy pótlódik, üres értékkel.
        self.assertEqual(row["ugytipus"], "")
        # A tényleges tulajdonos és a kiemelt közszereplő oszlop is
        # pótlódik, az alapértelmezett értékekkel.
        self.assertEqual(row["tenyleges_tulajdonos"], "ugyanaz")
        self.assertEqual(row["kkozszereplo"], "nem")
        self.assertEqual(row["irattar_hely"], "")

    def test_jub_alapbol_hamis_es_menteskor_megorzi(self):
        """A JÜB jelölő (jogugylet_biztonsag_ell) alapból nincs bepipálva;
        új ügy létrehozásakor és frissítéskor is megőrződik."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        row, _ = self.repo.get_case(case_id)
        self.assertFalse(row["jub"])
        self.insert_case(2025, "2025-02-01", ["Beta"], jub=True)
        self.assertEqual([r["jub"] for r in self.repo.list_cases()],
                         [True, False])

    def test_tulajdonos_es_kkozszereplo_alapertek_es_mentes(self):
        """Új ügy tényleges tulajdonosa alapból „ugyanaz”, a kiemelt
        közszereplő „nem”; mindkettő felülírható mentéskor."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        row, _ = self.repo.get_case(case_id)
        self.assertEqual(row["tenyleges_tulajdonos"], "ugyanaz")
        self.assertEqual(row["kkozszereplo"], "nem")
        self.assertEqual(row["irattar_hely"], "")
        masik = self.insert_case(2025, "2025-02-01", ["Beta"],
                                 tenyleges_tulajdonos="Beta Kft.",
                                 kkozszereplo="igen")
        row, _ = self.repo.get_case(masik)
        self.assertEqual(row["tenyleges_tulajdonos"], "Beta Kft.")
        self.assertEqual(row["kkozszereplo"], "igen")

    def test_ugytipus_mentese_es_javaslatok(self):
        """Az ügytípus szabad szöveg; a javaslatok a rögzített,
        nem üres típusokat adják vissza duplikátumok nélkül."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"],
                                   ugytipus="Peres eljárás")
        row, _ = self.repo.get_case(case_id)
        self.assertEqual(row["ugytipus"], "Peres eljárás")
        self.insert_case(2025, "2025-02-01", ["Beta"], ugytipus="Szerződéskötés")
        self.insert_case(2025, "2025-03-01", ["Gamma"], ugytipus="Peres eljárás")
        torolt = self.insert_case(2025, "2025-04-01", ["Delta"],
                                  ugytipus="Végrendelet")
        self.repo.delete_case(torolt)
        self.assertEqual(self.repo.list_ugytipusok(),
                         ["Peres eljárás", "Szerződéskötés", "Végrendelet"])
        # frissítéskor üres típus nem kerül a javaslatokba
        self.repo.save_case(case_id, {
            "datum": date(2025, 1, 10), "clients": ["Alfa"], "kockazat": "",
            "perszam": "", "megjegyzes": "", "jub": False, "ugytipus": "",
            "tenyleges_tulajdonos": "ugyanaz", "kkozszereplo": "nem",
        })
        self.assertEqual(self.repo.list_ugytipusok(),
                         ["Peres eljárás", "Szerződéskötés", "Végrendelet"])

    def test_parse_date_elfogadott_formatumok(self):
        self.assertEqual(parse_date("2025-03-15"), date(2025, 3, 15))
        self.assertEqual(parse_date("2025.03.15"), date(2025, 3, 15))
        self.assertEqual(parse_date("2025/3/15"), date(2025, 3, 15))
        self.assertEqual(parse_date("  2025.3.15  "), date(2025, 3, 15))

    def test_parse_date_hibas_input(self):
        for hibas in ("", "15.03.2025", "2025-13-01", "meg Egy hét"):
            self.assertIsNone(parse_date(hibas), repr(hibas))

    # ------------------------------------------------- újrászámozás (karbantartás)

    def test_renumber_datum_szerint_rendez(self):
        """Az újrászámozás a megadott éven belül a megbízás dátuma
        szerinti sorrendbe rendezi a sorszámokat; más évet nem
        érint, a terv önmagában nem módosít, utána a sorszámozás a
        legnagyobb új számnál folytatódik."""
        egy = self.insert_case(2025, "2025-03-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-01-05", ["Beta"])
        harom = self.insert_case(2025, "2025-02-01", ["Gamma"])
        negy = self.insert_case(2024, "2024-12-01", ["Delta"])
        terv = self.repo.renumber_plan(2025)
        self.assertEqual({id_: uj for id_, _ev, _regi, uj, _d, _u in terv},
                         {egy: 3, ketto: 1, harom: 2})
        # A terv nem módosít semmit.
        self.assertEqual(self.sorszamok(),
                         {egy: 1, ketto: 2, harom: 3, negy: 1})
        self.repo.renumber_cases(2025)
        self.assertEqual(self.sorszamok(),
                         {egy: 3, ketto: 1, harom: 2, negy: 1})
        self.assertEqual(self.repo.next_case_number(2025), 4)
        # A 2024-es sorszámozás érintetlen marad.
        self.assertEqual(self.repo.next_case_number(2024), 2)

    def test_renumber_lomtarban_levo_ugyekkel(self):
        """A Lomtárban lévő ügyek is a dátum szerinti helyükre
        számozódnak."""
        egy = self.insert_case(2025, "2025-02-01", ["Alfa"])
        torolt = self.insert_case(2025, "2025-01-05", ["Beta"])
        self.repo.delete_case(torolt)
        harom = self.insert_case(2025, "2025-03-10", ["Gamma"])
        self.repo.renumber_cases(2025)
        self.assertEqual(self.sorszamok(), {egy: 2, torolt: 1, harom: 3})

    def test_renumber_azonos_datum_stabil_sorrend(self):
        """Azonos dátumú ügyek megtartják a jelenlegi sorrendjüket."""
        egy = self.insert_case(2025, "2025-06-01", ["Alfa"])
        ketto = self.insert_case(2025, "2025-06-01", ["Beta"])
        harom = self.insert_case(2025, "2025-01-01", ["Gamma"])
        self.repo.renumber_cases(2025)
        self.assertEqual(self.sorszamok(), {egy: 2, ketto: 3, harom: 1})

    def test_renumber_ures_ev(self):
        """Ügy nélküli évre a terv üres, és semmi sem történik."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.assertEqual(self.repo.renumber_plan(2023), [])
        self.assertEqual(self.repo.renumber_cases(2023), [])
        self.assertEqual(self.sorszamok(), {egy: 1})

    def test_renumber_ervenytelen_datum_hibat_dob(self):
        """Nem értelmezhető dátum esetén hibát dob, és semmi sem
        változik; más évben lévő hibás dátum viszont nem akadályozza
        az újrászámozást."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        masik_ev = self.insert_case(2024, "2024-06-01", ["Beta"])
        self.conn.execute(
            "UPDATE ugy SET megbizas_datum = 'gibberish' WHERE id = ?",
            (egy,))
        self.conn.commit()
        with self.assertRaises(ValueError):
            self.repo.renumber_plan(2025)
        with self.assertRaises(ValueError):
            self.repo.renumber_cases(2025)
        self.assertEqual(self.sorszamok(), {egy: 1, masik_ev: 1})
        # A hibás dátum a 2024-es ügyben nem akadályozza a 2025-ös
        # év újrászámozását.
        self.conn.execute(
            "UPDATE ugy SET megbizas_datum = '2025-01-10' WHERE id = ?",
            (egy,))
        self.conn.execute(
            "UPDATE ugy SET megbizas_datum = 'gibberish' WHERE id = ?",
            (masik_ev,))
        self.conn.commit()
        self.repo.renumber_cases(2025)
        self.assertEqual(self.sorszamok(), {egy: 1, masik_ev: 1})

    # ------------------------------------------------- ügy áthelyezése másik évbe

    def test_move_case_masik_evbe(self):
        """Az áthelyezés a céltév következő szabad sorszámára teszi az
        ügyet, a dátumot módosítja, a régi száma nem kerül újra
        kiosztásra."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2026, "2026-02-01", ["Beta"])
        self.assertEqual(self.repo.move_case(
            case_id, parse_date("2026-03-15")), (2026, 2))
        row = self.conn.execute(
            "SELECT ev, sorszam, megbizas_datum FROM ugy WHERE id = ?",
            (case_id,)).fetchone()
        self.assertEqual((row["ev"], row["sorszam"],
                          row["megbizas_datum"]), (2026, 2, "2026-03-15"))
        # A régi (2025/1) szám nem kerül újra kiosztásra.
        self.assertEqual(self.repo.next_case_number(2025), 2)
        self.assertEqual(self.repo.next_case_number(2026), 3)

    def test_move_case_ugyanabba_az_evbe_hibat_dob(self):
        """Ugyanabba az évbe áthelyezni nem lehet; semmi sem változik."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        with self.assertRaises(ValueError):
            self.repo.move_case(case_id, parse_date("2025-06-01"))
        self.assertEqual(self.sorszamok(), {case_id: 1})
        self.assertEqual(self.repo.next_case_number(2025), 2)

    def test_find_case_id(self):
        """Az év/sorszám alapján megtalálható az ügyazonosító."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.assertEqual(self.repo.find_case_id(2025, 1), egy)
        self.assertIsNone(self.repo.find_case_id(2025, 9))
        self.assertIsNone(self.repo.find_case_id(2030, 1))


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
        """--yes nélkül a szkript csak kilistázza a változást."""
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


class TestNevJavaslatok(unittest.TestCase):
    """Ügyfélnév-javaslatok szövegalakja (mindig lefut, GUI nélkül)."""

    def test_fold_text_ekezet_es_betumeret_mentes(self):
        self.assertEqual(gui.fold_text("Kovács Őzdi Ügynök"),
                         "kovacs ozdi ugynok")
        self.assertEqual(gui.fold_text("Teszt Kft."), "teszt kft.")
        self.assertEqual(gui.fold_text(""), "")


def gui_available():
    try:
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(gui_available(), "kijelzo (DISPLAY) es tkinter szukseges")
class TestGui(TestCaseWithTempDb):
    """GUI-viselkedés: lista, szerkesztő dialógus, figyelmeztetések.

    A messagebox-hívásokat stub-bal váltjuk ki, a válaszokat a
    `self.valasz` függvény adja meg.
    """

    VALTAS_MEGSE = None   # "Mégse" gomb
    VALTAS_NEM = False    # "Nem" (eldob) gomb
    VALTAS_IGEN = True    # "Igen" (mentés) gomb

    def setUp(self):
        super().setUp()
        self.valasz = None
        self.kerdesek = []
        patcher = mock.patch.object(
            app_module.messagebox, "askyesnocancel",
            side_effect=lambda *a, **k: self.kerdesek.append(a) or self.valasz)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hibak = []
        error_patcher = mock.patch.object(
            app_module.messagebox, "showerror",
            side_effect=lambda *a, **k: self.hibak.append(a) or None)
        error_patcher.start()
        self.addCleanup(error_patcher.stop)
        info_patcher = mock.patch.object(
            app_module.messagebox, "showinfo",
            side_effect=lambda *a, **k: None)
        info_patcher.start()
        self.addCleanup(info_patcher.stop)
        self.app = CaseManagerApp(self.repo)
        self.addCleanup(self.app.destroy)

    def kivalaszt(self, case_id):
        self.app.refresh_list()
        self.app.list_panel.select(case_id)
        self.app.update()

    def modosit(self, case_id):
        """Szerkesztő ablak megnyitása a megadott ügyre."""
        self.kivalaszt(case_id)
        self.app.edit_selected()
        self.app.update()
        return self.app._editor.form

    def uj_ugy(self):
        """Szerkesztő ablak megnyitása üres, új ügyre."""
        self.app.new_case()
        self.app.update()
        return self.app._editor.form

    def lista_sorrend(self):
        """Az ügyazonosítók a listában látható sorrendben."""
        return [int(i) for i in self.app.list_panel.tree.get_children()]

    def test_foablak_gombsora_es_lomtar(self):
        """A lista alatt egyetlen gombsor van: Módosít, Új ügy és Törlés
        balról, a Lomtár gomb ugyanabban a sorban jobbra; Módosít és
        Törlés kijelölés nélkül tiltott, kijelölt ügynél aktív."""
        self.assertEqual([btn.cget("text") for btn in self.app.main_buttons],
                         ["Módosít", "Új ügy", "Törlés"])
        self.assertEqual(self.app.trash_button.cget("text"), "Lomtár")
        # Mind a négy gomb ugyanabban a sorban van.
        sorok = {btn.master for btn in
                 (*self.app.main_buttons, self.app.trash_button)}
        self.assertEqual(len(sorok), 1)
        self.assertTrue(self.app.edit_button.instate(["disabled"]))
        self.assertTrue(self.app.delete_button.instate(["disabled"]))
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        self.assertFalse(self.app.edit_button.instate(["disabled"]))
        self.assertFalse(self.app.delete_button.instate(["disabled"]))

    def test_szerkeszto_kulon_dialógusban(self):
        """Módosításra az adatlap külön Toplevel ablakban nyílik, a
        listán dupla kattintás is megnyitja, és Bezár bezárja."""
        self.assertIsNone(self.app._editor)
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        self.assertIsInstance(self.app._editor, tk.Toplevel)
        self.assertEqual(form.master, self.app._editor)
        self.assertEqual(self.app._editor.title(),
                         "Ügy szerkesztése – 2025/1")
        self.assertEqual(self.app.current_id, case_id)
        self.app.close_editor()
        self.assertIsNone(self.app._editor)
        # A listán dupla kattintásra is a szerkesztő nyílik.
        self.assertIn("<Double-Button-1>", self.app.list_panel.tree.bind())

    def test_szerkeszto_bezaras_modositasnál_kerdez(self):
        """A szerkesztő ablak bezárása el nem mentett módosításnál
        figyelmeztet; Mégse esetén nyitva marad, Nem esetén bezárul."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_entry(form.datum_entry, "2025.01.15")
        self.valasz = self.VALTAS_MEGSE
        self.app.close_editor()
        self.assertTrue(self.app._editor.winfo_exists())
        self.valasz = self.VALTAS_NEM
        self.app.close_editor()
        self.assertIsNone(self.app._editor)
        self.assertIsNone(self.app.current_id)

    def test_gombok_ikonositottak(self):
        """Az összes műveleti gomb (Módosít, Új ügy, Törlés, Lomtár,
        Mentés, Bezár) ikont kap."""
        form = self.uj_ugy()
        self.assertEqual([btn.cget("text") for btn in form.action_buttons],
                         ["Mentés", "Bezár"])
        ikonos = (self.app.edit_button, self.app.new_button,
                  self.app.delete_button, self.app.trash_button,
                  *form.action_buttons)
        self.assertTrue(all(btn.cget("image") for btn in ikonos))

    def test_elonezet_panel(self):
        """A lista és a gombsor közti előnézeti panel a kijelölt ügy
        listában nem szereplő adatait mutatja; kijelölés nélkül
        „—” értékek állnak benne."""
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"], perszam="P.2025.1.",
            megjegyzes="Hosszú megjegyzés szöveg",
            tenyleges_tulajdonos="Alfa Kft.", kkozszereplo="igen")
        self.app.refresh_list()
        self.app.update()
        p = self.app.preview_panel
        self.assertEqual(p.perszam_var.get(), "—")
        self.assertEqual(p.megjegyzes_var.get(), "—")
        self.kivalaszt(case_id)
        self.assertEqual(p.perszam_var.get(), "P.2025.1.")
        self.assertEqual(p.tulajdonos_var.get(), "Alfa Kft.")
        self.assertEqual(p.kkozszereplo_var.get(), "igen")
        self.assertEqual(p.megjegyzes_var.get(), "Hosszú megjegyzés szöveg")
        # A Megjegyzés külön, jobb oldali oszlopban jelenik meg.
        self.app.update()
        self.assertGreater(p.megjegyzes_label.winfo_rootx(),
                           p.perszam_label.winfo_rootx())
        # Törlés után, üres listában újra a „—” áll.
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.app.update()
        self.assertEqual(p.perszam_var.get(), "—")
        self.assertEqual(p.megjegyzes_var.get(), "—")

    def test_elonezet_mentes_utan_frissul(self):
        """A szerkesztőben mentett módosítás a listába visszatöltés
        után az előnézetben is megjelenik."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_text(form.megjegyzes_text, "Új megjegyzés")
        self.app.save_case()
        self.app.update()
        self.assertEqual(self.app.preview_panel.megjegyzes_var.get(),
                         "Új megjegyzés")

    def test_lista_megjeleniti_az_ugyeket(self):
        case_id = self.insert_case(
            2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"],
            kockazat="alacsony", ugytipus="Szerződéskötés")
        self.app.refresh_list()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[0], "2025/1")
        self.assertEqual(values[1], "Kovács Anna; Nagy Béla")
        self.assertEqual(values[2], "Szerződéskötés")
        self.assertEqual(values[3], "2025-01-10")
        self.assertEqual(values[4], "alacsony")
        self.assertEqual(
            self.app.list_panel.tree.heading("ugytipus", "text"), "Ügytípus")

    def test_irattar_hely_szerkesztheto_es_a_lista_vegere_kerul(self):
        """Az irattár hely mező visszatöltődik, menthető, és a lista
        utolsó oszlopában jelenik meg."""
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"], irattar_hely="Polc 3")
        self.app.refresh_list()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[6], "Polc 3")
        self.assertEqual(
            self.app.list_panel.tree.heading("irattar_hely", "text"),
            "Irattár hely")

        form = self.modosit(case_id)
        self.assertEqual(form.irattar_hely_entry.get(), "Polc 3")
        gui.set_entry(form.irattar_hely_entry, "Szekrény 2")
        self.app.save_case()
        self.app.update()
        row, _clients = self.repo.get_case(case_id)
        self.assertEqual(row["irattar_hely"], "Szekrény 2")
        self.assertEqual(
            self.app.list_panel.tree.item(str(case_id), "values")[6],
            "Szekrény 2")

    def test_mentes_gomb_modositasig_tiltva(self):
        """A Mentés gomb betöltés után tiltva, csak el nem mentett
        módosítás esetén kattintható."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        self.assertTrue(form.save_button.instate(["disabled"]))
        gui.set_entry(form.datum_entry, "2025-01-11")
        form.datum_entry.focus_force()
        self.app.update()
        form.datum_entry.event_generate("<KeyRelease>")
        self.assertFalse(form.save_button.instate(["disabled"]))
        self.app.save_case()
        self.app.update()
        self.assertTrue(form.save_button.instate(["disabled"]))

    def test_mentes_gomb_ugyfel_es_javaslat_valtozasra_aktival(self):
        """Ügyfél felvétele és ügytípus-javaslat elfogadása (programozott
        mezőbeírás) is aktiválja a Mentés gombot."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2026, "2026-01-05", ["Beta"],
                         ugytipus="Szerződéskötés")
        form = self.modosit(case_id)
        gui.set_entry(form.client_editor.entry, "Bővítés")
        form.client_editor.add()
        self.assertFalse(form.save_button.instate(["disabled"]))
        self.app.save_case()
        self.app.update()
        self.assertTrue(form.save_button.instate(["disabled"]))
        gui.set_entry(form.ugytipus_entry.entry, "Szerz")
        form.ugytipus_entry._update_suggestions()
        form.ugytipus_entry._on_return()
        self.assertEqual(form.ugytipus_entry.get(), "Szerződéskötés")
        self.assertFalse(form.save_button.instate(["disabled"]))

    def test_mentes_masik_evvel_hibat_ad(self):
        """Meglévő ügy dátuma nem módosítható másik évre mentéssel."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_entry(form.datum_entry, "2026-01-15")
        self.app.save_case()
        self.assertEqual(self.hibak[0][0], "Év nem módosítható")
        row = self.conn.execute(
            "SELECT ev, megbizas_datum FROM ugy WHERE id = ?",
            (case_id,)).fetchone()
        self.assertEqual((row["ev"], row["megbizas_datum"]),
                         (2025, "2025-01-10"))
        self.assertEqual(self.app.current_id, case_id)

    def test_mentes_even_beluli_datumjavitas_mukodik(self):
        """Az éven belüli dátumjavítás mentéssel működik."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_entry(form.datum_entry, "2025-01-20")
        self.app.save_case()
        self.app.update()
        self.assertEqual(self.hibak, [])
        row = self.conn.execute(
            "SELECT megbizas_datum FROM ugy WHERE id = ?",
            (case_id,)).fetchone()
        self.assertEqual(row["megbizas_datum"], "2025-01-20")
        for btn in form.action_buttons:
            self.assertTrue(str(btn.cget("image")),
                            f"{btn.cget('text')} nincs ikonositva")

    def test_kijeloles_nem_nit_szerkesztot_es_nem_kerdez(self):
        """A listán kijelölés önmagában nem nyit szerkesztőt és nem
        kérdez."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(egy)
        self.kivalaszt(ketto)
        self.assertIsNone(self.app._editor)
        self.assertIsNone(self.app.current_id)
        self.assertEqual(self.kerdesek, [])

    def test_valtas_megse_esett_marad(self):
        """Módosítás megszakítása (Mégse) esetén a szerkesztő az
        eredeti ügyön marad, a listán is az eredeti ügy van kijelölve."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(egy)
        gui.set_entry(form.datum_entry, "2025.06.15")
        self.valasz = self.VALTAS_MEGSE
        self.modosit(ketto)
        self.assertEqual(self.app.current_id, egy)
        self.assertEqual(self.app.list_panel.selected_id(), egy)
        self.assertEqual(form.datum_entry.get(), "2025.06.15")

    def test_valtas_nem_eldobja_a_modositasokat(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(egy)
        gui.set_entry(form.datum_entry, "2025.06.15")
        self.valasz = self.VALTAS_NEM
        form = self.modosit(ketto)
        self.assertEqual(self.app.current_id, ketto)
        self.assertEqual(form.datum_entry.get(), "2025-02-01")

    def test_valtas_igen_ementi_a_modositasokat(self):
        """Új ügy gomb el nem mentett módosítások esetén figyelmeztet;
        Igen esetén menti, majd üres adatlapot ad."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(ketto)
        form.client_editor.listbox.insert("end", "Gamma Bt.")
        self.valasz = self.VALTAS_IGEN
        form = self.uj_ugy()
        self.app.update()
        self.assertEqual(self.clients_of(ketto), ["Beta", "Gamma Bt."])
        self.assertIsNone(self.app.current_id)
        self.assertEqual(form.client_editor.listbox.size(), 0)

    def test_mentes_hibas_datummal_nem_valt(self):
        """Ha a mentés (Igen) hibás dátum miatt nem sikerül, a
        szerkesztő az eredeti ügyön marad."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(ketto)
        gui.set_entry(form.datum_entry, "hibás dátum")
        self.valasz = self.VALTAS_IGEN  # mentést próbál, de hibát dob
        self.modosit(egy)
        self.assertEqual(self.app.current_id, ketto)
        self.assertTrue(self.hibak, "nem jelent meg hibaüzenet")

    def test_mentes_uj_ugyet_kiallit(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.app.refresh_list()
        form = self.uj_ugy()
        gui.set_entry(form.datum_entry, "2025.09.20")
        form.client_editor.listbox.insert("end", "Új Ügyfél Kft.")
        form.kockazat_var.set("fokozott")
        gui.set_text(form.perszam_text, "P.2025.123.")
        self.app.save_case()
        self.app.update()
        row, clients = self.repo.get_case(self.app.current_id)
        self.assertEqual(f"{row['ev']}/{row['sorszam']}", "2025/2")
        self.assertEqual(row["megbizas_datum"], "2025-09-20")
        self.assertEqual(row["kockazat"], "fokozott")
        self.assertEqual(row["perszam"], "P.2025.123.")
        self.assertEqual(clients, ["Új Ügyfél Kft."])
        self.assertEqual(self.app._editor.form.ugyszam_var.get(), "2025/2")

    def test_jub_checkbox_es_listaoszlop(self):
        """A JÜB jelölőnégyzet betöltéskor veszi fel az ügy értékét;
        a listában az „x” jelzi a bejelölt ügyeket."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"], jub=True)
        self.app.refresh_list()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[5], "x")
        self.assertEqual(
            self.app.list_panel.tree.heading("jub", "text"), "JÜB")
        form = self.modosit(case_id)
        self.assertTrue(form.jub_var.get())
        form.jub_var.set(False)
        self.app.save_case()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[5], "")
        row, _ = self.repo.get_case(case_id)
        self.assertFalse(row["jub"])

    def test_tulajdonos_es_kkozszereplo_mezok(self):
        """A Tényleges tulajdonos mező és a kiemelt közszereplő
        legördülő az alapértelmezett értékekkel indul; a mentés elmenti,
        a betöltés visszatölti, az „Új ügy” visszaállítja az alapértéket."""
        form = self.uj_ugy()
        self.assertEqual(form.tulajdonos_entry.get(), "ugyanaz")
        self.assertEqual(form.kkozszereplo_var.get(), "nem")
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"],
            tenyleges_tulajdonos="Alfa társtulajdonosa",
            kkozszereplo="igen")
        form = self.modosit(case_id)
        self.assertEqual(form.tulajdonos_entry.get(),
                         "Alfa társtulajdonosa")
        self.assertEqual(form.kkozszereplo_var.get(), "igen")
        gui.set_entry(form.tulajdonos_entry, "ugyanaz")
        form.kkozszereplo_var.set("nem")
        self.app.save_case()
        self.app.update()
        row, _ = self.repo.get_case(case_id)
        self.assertEqual(row["tenyleges_tulajdonos"], "ugyanaz")
        self.assertEqual(row["kkozszereplo"], "nem")
        # Az Új ügy gomb a nyitva lévő szerkesztőt üríti ki.
        form = self.uj_ugy()
        self.assertEqual(form.tulajdonos_entry.get(), "ugyanaz")
        self.assertEqual(form.kkozszereplo_var.get(), "nem")

    def test_ugytipus_javaslat_es_mentes(self):
        """Az Ügytípus mező javasol és Enterrel kiegészül; a mentés
        elmenti, a betöltés visszatölti az értéket."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"],
                                 ugytipus="Szerződéskötés")
        form = self.modosit(egy)
        editor = form.ugytipus_entry
        self.assertEqual(editor.get(), "")
        gui.set_entry(editor.entry, "szerz")
        editor._update_suggestions()
        self.assertTrue(editor._popup.visible())
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Szerződéskötés",))
        editor._on_return()
        self.assertEqual(editor.get(), "Szerződéskötés")
        self.app.save_case()
        self.app.update()
        row, _ = self.repo.get_case(egy)
        self.assertEqual(row["ugytipus"], "Szerződéskötés")
        form = self.modosit(ketto)
        self.assertEqual(form.ugytipus_entry.get(), "Szerződéskötés")

    def test_torles_lomtarba_kerul(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM ugy WHERE torolve = 0").fetchone()[0], 0)
        self.assertIsNone(self.app.current_id)
        self.assertEqual(
            [r["id"] for r in self.repo.list_deleted()], [case_id])

    def test_torles_zarja_a_szerkesztot(self):
        """Ha a szerkesztő épp a törölt ügyet tartja nyitva, a törlés
        bezárja."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.modosit(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.assertIsNone(self.app._editor)
        self.assertIsNone(self.app.current_id)
        self.assertEqual(
            [r["id"] for r in self.repo.list_deleted()], [case_id])

    def test_torles_adatbazis_hibanal_marad(self):
        """Sikertelen törlés esetén hibaüzenet jelenik meg, az ügy
        változatlanul megmarad a listában."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True), \
             mock.patch.object(self.repo, "delete_case",
                               side_effect=sqlite3.OperationalError(
                                   "database is locked")):
            self.app.delete_case()
        self.assertEqual(self.hibak[0][0], "Adatbázis hiba")
        self.assertEqual(len(self.repo.list_cases()), 1)
        self.assertTrue(self.app.list_panel.has(case_id))

    def test_lomtarablak_visszaallit(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.app.trash_button.invoke()
        self.app.update()
        trash = self.app._trash
        self.assertEqual(trash.selected_id(), None)
        trash.tree.selection_set(str(case_id))
        trash.tree.update_idletasks()
        self.assertEqual(trash.selected_id(), case_id)
        self.app._restore_case(trash.selected_id())
        self.app.update()
        self.assertEqual(
            [r["id"] for r in self.repo.list_cases()], [case_id])
        self.assertEqual(len(trash.tree.get_children()), 0)

    def test_ugyfel_hozzaad_es_eltavolit(self):
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Teszt Elek")
        editor.add()
        editor.add()  # üres név ne kerüljön be
        self.assertEqual(editor.names(), ["Teszt Elek"])
        # Ugyanaz a név más ékezettel/kisbetűvel sem kerül be újra.
        gui.set_entry(editor.entry, "teszt elek")
        editor.add()
        gui.set_entry(editor.entry, "Tészt Elék")
        editor.add()
        self.assertEqual(editor.names(), ["Teszt Elek"])
        editor.listbox.selection_set(0)
        editor.remove_selected()
        self.assertEqual(editor.names(), [])

    def test_ugyfelnev_javaslat_toredek_alapjan(self):
        """Gépelés közben a beírt töredékre illeszkedő nevek jelennek
        meg a javaslatlistában, ékezetek nélkül is; a lista nem vesz
        el a fókuszt a névmezőtől."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        self.insert_case(2025, "2025-02-01", ["Teszt Kft."])
        editor = self.uj_ugy().client_editor
        editor.entry.focus_force()
        self.app.update()
        gui.set_entry(editor.entry, "Kov")
        editor.entry.event_generate("<KeyRelease>", keysym="v")
        self.app.update()
        self.assertTrue(editor._popup.visible())
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Kovács Anna",))
        # kisbetűs, ékezet nélküli töredék is illeszkedik
        gui.set_entry(editor.entry, "kov")
        editor._update_suggestions()
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Kovács Anna",))
        gui.set_entry(editor.entry, "nincsilyen")
        editor._update_suggestions()
        self.assertFalse(editor._popup.visible())

    def test_ugyfelnev_valos_gepeles_tovabb_mukodik(self):
        """Regression: az első karakter után is folytatható a gépelés,
        a javaslatlista nem vesz el fókuszt a névmezőtől."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        editor = self.uj_ugy().client_editor
        editor.entry.focus_force()
        self.app.update()
        for i, char in enumerate("Kov", start=1):
            editor.entry.event_generate("<KeyPress>", keysym=char)
            editor.entry.event_generate("<KeyRelease>", keysym=char)
            self.app.update()
            self.assertEqual(editor.entry.get(), "Kov"[:i])
            self.assertEqual(editor.entry.focus_displayof(), editor.entry)
        self.assertTrue(editor._popup.visible())
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Kovács Anna",))

    def test_ugyfelnev_javaslat_nevek_gomb_mindent_mutat(self):
        """A Nevek gomb üres névmezőnél a teljes névlistát nyitja meg."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        editor = self.uj_ugy().client_editor
        editor._toggle_popup()
        self.assertTrue(editor._popup.visible())
        self.assertEqual(sorted(editor._popup.listbox.get(0, "end")),
                         ["Kovács Anna", "Nagy Béla"])
        editor._toggle_popup()
        self.assertFalse(editor._popup.visible())

    def test_ugyfelnev_javaslat_enter_kiegeszit(self):
        """Enter a kijelölt javaslatot a mezőbe írja; második Enter
        már felveszi az ügyféllistába."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna"])
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Kov")
        editor._update_suggestions()
        editor._on_return()
        self.assertEqual(editor.entry.get(), "Kovács Anna")
        self.assertEqual(editor.names(), [])
        editor._on_return()
        self.assertEqual(editor.names(), ["Kovács Anna"])

    def test_ugyfelnev_teljes_nev_enter_felvesz(self):
        """Ha a beírt név maga a kijelölt javaslat, egy Enter elég."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna"])
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Kovács Anna")
        editor._update_suggestions()
        editor._on_return()
        self.assertEqual(editor.names(), ["Kovács Anna"])
        self.assertEqual(editor.entry.get(), "")

    def test_ugyfelnev_nyilakkal_leptetheto(self):
        self.insert_case(2025, "2025-01-10", ["Alfa Bt.", "Alfa Gamma"])
        editor = self.uj_ugy().client_editor
        editor.entry.focus_force()
        self.app.update()
        gui.set_entry(editor.entry, "Alfa")
        editor._update_suggestions()
        self.assertEqual(editor._popup.active_text(), "Alfa Bt.")
        editor.entry.event_generate("<KeyRelease>", keysym="Down")
        self.assertEqual(editor._popup.active_text(), "Alfa Gamma")
        editor.entry.event_generate("<KeyRelease>", keysym="Down")
        self.assertEqual(editor._popup.active_text(), "Alfa Gamma")
        editor.entry.event_generate("<KeyRelease>", keysym="Up")
        self.assertEqual(editor._popup.active_text(), "Alfa Bt.")
        editor._on_return()
        self.assertEqual(editor.entry.get(), "Alfa Bt.")

    def test_ugyfelnev_szabadon_irhato_marad(self):
        """A javaslatok nem gátolják új, még nem rögzített név beírását."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna"])
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Új Ügyfél Kft.")
        editor._update_suggestions()  # nincs találat: nem nyílik lista
        self.assertFalse(editor._popup.visible())
        editor._on_return()
        self.assertEqual(editor.names(), ["Új Ügyfél Kft."])
        self.assertEqual(editor.entry.get(), "")

    def test_menuben_ugy_es_szerviz_menu_van(self):
        menubar = self.app.nametowidget(self.app.cget("menu"))
        labels = [menubar.entrycget(i, "label")
                  for i in range(menubar.index("end") + 1)
                  if menubar.type(i) == "cascade"]
        self.assertIn("Ügy", labels)
        self.assertIn("Szervíz", labels)

    def test_adatmentes_fajlba_ir(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        path = os.path.join(self._tmpdir.name, "mentes.db")
        with mock.patch.object(app_module.filedialog,
                               "asksaveasfilename",
                               return_value=path), \
             mock.patch.object(app_module.messagebox, "showinfo") as info:
            self.app.backup_data()
        self.assertTrue(os.path.exists(path))
        masolat = connect(path)
        self.addCleanup(masolat.close)
        self.assertEqual(len(CaseRepository(masolat).list_cases()), 1)
        info.assert_called_once()

    def test_adatmentes_megszakitas_nem_ir_fajlt(self):
        path = os.path.join(self._tmpdir.name, "mentes.db")
        with mock.patch.object(app_module.filedialog,
                               "asksaveasfilename", return_value=""):
            self.app.backup_data()
        self.assertFalse(os.path.exists(path))

    def test_ev_szuro_a_listaban(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2026, "2026-01-05", ["Beta"])
        self.app.refresh_list()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 2)
        fp = self.app.list_panel.filter_panel
        fp.ev_var.set("2025")
        self.app.refresh_list()
        self.assertEqual(
            self.app.list_panel.tree.get_children(), (str(egy),))
        fp.ev_var.set("minden év")
        self.app.refresh_list()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 2)

    def test_kereses_a_listaban(self):
        self.insert_case(2025, "2025-01-10", ["Nagy Bela"])
        self.insert_case(2025, "2025-02-01", ["Teszt Kft."])
        self.app.refresh_list()
        fp = self.app.list_panel.filter_panel
        gui.set_entry(fp.keres_entry, "Nagy")
        # A Tk billentyű-eseményei csak fókuszált widgetnél váltanak
        # ki kötést.
        fp.keres_entry.focus_force()
        self.app.update()
        fp.keres_entry.event_generate("<KeyRelease>")
        self.app.update()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 1)
        fp.keres_entry.event_generate("<Escape>")
        self.app.update()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 2)

    # ------------------------------------------------------------- rendezés

    def test_lista_rendezese_ugyszam_szerint(self):
        """Az ügyszám oszlop rendezése a nyilvántartás konvencióját
        követi: az év mindig csökkenő (újabb év felül), a sorszám
        kattintásra numerikusan növekvő, majd csökkenő (2025/2 a
        2025/11 előtt)."""
        for i in range(1, 12):
            self.insert_case(2025, f"2025-01-{i:02d}", [f"Alfa {i}"])
        self.insert_case(2026, "2026-01-05", ["Gamma"])
        self.insert_case(2024, "2024-01-05", ["Beta"])
        self.app.refresh_list()
        panel = self.app.list_panel
        # A fejléc kattintásra van kötve.
        self.assertTrue(panel.tree.heading("ugyszam", "command"))
        panel.sort_by("ugyszam")
        self.assertEqual(
            [panel.tree.set(i, "ugyszam")
             for i in panel.tree.get_children()],
            ["2026/1"] + [f"2025/{n}" for n in range(1, 12)] + ["2024/1"])
        panel.sort_by("ugyszam")
        self.assertEqual(
            [panel.tree.set(i, "ugyszam")
             for i in panel.tree.get_children()],
            ["2026/1"] + [f"2025/{n}" for n in range(11, 0, -1)]
            + ["2024/1"])

    def test_lista_rendezese_szoveges_oszlop_szerint(self):
        """Az ügyfelek, ügytípus és kockázat oszlop ékezet- és
        kis/nagybetű-mentesen rendez; az üres kockázat a lista
        végén marad mindkét irányban."""
        egy = self.insert_case(2025, "2025-01-10", ["Kovács"],
                               ugytipus="Peres eljárás", kockazat="fokozott")
        ketto = self.insert_case(2025, "2025-02-01", ["Álmos"],
                                 ugytipus="Zálogjog", kockazat="alacsony")
        harom = self.insert_case(2025, "2025-03-01", ["bárd"],
                                 ugytipus="adásvétel")
        self.app.refresh_list()
        panel = self.app.list_panel
        panel.sort_by("ugyfelek")
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])
        panel.sort_by("ugytipus")
        self.assertEqual(self.lista_sorrend(), [harom, egy, ketto])
        panel.sort_by("kockazat")
        self.assertEqual(self.lista_sorrend(), [ketto, egy, harom])
        panel.sort_by("kockazat")
        self.assertEqual(self.lista_sorrend(), [egy, ketto, harom])

    def test_lista_rendezese_datum_es_jub_szerint(self):
        """Megbízás dátuma és JÜB oszlop rendezése; a kijelölés a
        rendezésnél megmarad, és a rendezés frissítés után is
        fennáll (a fill újra alkalmazza)."""
        egy = self.insert_case(2025, "2025-03-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-01-05", ["Beta"], jub=True)
        harom = self.insert_case(2025, "2025-02-01", ["Gamma"], jub=True)
        self.app.refresh_list()
        panel = self.app.list_panel
        panel.sort_by("datum")
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])
        # A bepipált JÜB az élre kerül, a pipa nélküli a végére.
        panel.sort_by("jub")
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])
        panel.sort_by("datum")
        panel.tree.selection_set(str(egy))
        self.assertEqual(panel.selected_id(), egy)
        self.app.refresh_list()
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])

    def test_form_load_utallapot_mentettnek_jelol(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        self.assertFalse(form.is_modified())
        form.client_editor.listbox.insert("end", "Bővítés")
        self.assertTrue(form.is_modified())


if __name__ == "__main__":
    unittest.main()
