#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Adatréteg-tesztek: séma, ügyszámozás, perzisztencia, karbantartás.

Futtatás:
    /usr/bin/python3 -m unittest test_adatbazis -v
"""

import os
import sqlite3
import unittest
from datetime import date

from database import CaseRepository, connect, parse_date
from testcommon import TestCaseWithTempDb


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
        old_path = os.path.join(self._tmpdir.name, "regi.db")
        conn = sqlite3.connect(old_path)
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
        self.assertEqual(parse_date("2025.03.15."), date(2025, 3, 15))
        self.assertEqual(parse_date("20250315"), date(2025, 3, 15))
        self.assertEqual(parse_date("  2025.3.15  "), date(2025, 3, 15))

    def test_parse_date_hibas_input(self):
        for hibas in ("", "15.03.2025", "2025-13-01", "meg Egy hét",
                      "2025/03/15", "2025/03.15"):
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

    # ------------------------------------------------- ügyszám javítása

    def test_change_case_number_szabad_szamra(self):
        """A javítás az éven belül a szabad sorszámra teszi az ügyet,
        és a soron következő kiadható sorszám az év legnagyobb
        sorszáma után folytatódik."""
        egy = self.insert_case(2024, "2024-01-10", ["Alfa"])
        ketto = self.insert_case(2024, "2024-02-01", ["Beta"])
        harom = self.insert_case(2024, "2024-03-01", ["Gamma"])
        # A 2-es ügy elköltözik másik évbe: a 2024-es évben rés marad.
        self.repo.move_case(ketto, parse_date("2023-06-01"))
        self.assertEqual(
            self.repo.change_case_number(harom, 2), (2024, 2))
        self.assertEqual(self.sorszamok(), {egy: 1, ketto: 1, harom: 2})
        self.assertEqual(self.repo.peek_next_case_number(2024), 3)

    def test_change_case_number_foglalt_szam_hibat_dob(self):
        """Aktív ügy által foglalt sorszámra nem lehet javítani; semmi
        sem változik."""
        egy = self.insert_case(2024, "2024-01-10", ["Alfa"])
        ketto = self.insert_case(2024, "2024-02-01", ["Beta"])
        with self.assertRaises(ValueError):
            self.repo.change_case_number(egy, 2)
        self.assertEqual(self.sorszamok(), {egy: 1, ketto: 2})

    def test_change_case_number_lomtarban_foglalt(self):
        """A Lomtárban lévő ügy sorszáma is foglalt, mert a
        visszaállítása ütközne."""
        egy = self.insert_case(2024, "2024-01-10", ["Alfa"])
        ketto = self.insert_case(2024, "2024-02-01", ["Beta"])
        self.repo.delete_case(ketto)
        with self.assertRaises(ValueError):
            self.repo.change_case_number(egy, 2)
        self.assertEqual(self.sorszamok(), {egy: 1, ketto: 2})

    def test_change_case_number_feljebb_sorszamlat_frissit(self):
        """Felfelé javított sorszám után a soron következő kiadható
        sorszám az új, legnagyobb szám után következik."""
        egy = self.insert_case(2024, "2024-01-10", ["Alfa"])
        ketto = self.insert_case(2024, "2024-02-01", ["Beta"])
        self.assertEqual(
            self.repo.change_case_number(egy, 5), (2024, 5))
        self.assertEqual(self.sorszamok(), {egy: 5, ketto: 2})
        self.assertEqual(self.repo.peek_next_case_number(2024), 6)

    def test_change_case_number_ervenytelen_bemenetek(self):
        """Nem létező ügy, a jelenlegivel egyező, nem pozitív vagy nem
        egész sorszám esetén hibát dob; semmi sem változik."""
        egy = self.insert_case(2024, "2024-01-10", ["Alfa"])
        for uj_sorszam in (1, 0, -3, "kettő", 2.5):
            with self.assertRaises(ValueError):
                self.repo.change_case_number(egy, uj_sorszam)
        with self.assertRaises(ValueError):
            self.repo.change_case_number(999, 2)
        self.assertEqual(self.sorszamok(), {egy: 1})
        self.assertEqual(self.repo.peek_next_case_number(2024), 2)

    def test_find_case_id(self):
        """Az év/sorszám alapján megtalálható az ügyazonosító."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.assertEqual(self.repo.find_case_id(2025, 1), egy)
        self.assertIsNone(self.repo.find_case_id(2025, 9))
        self.assertIsNone(self.repo.find_case_id(2030, 1))


if __name__ == "__main__":
    unittest.main()
