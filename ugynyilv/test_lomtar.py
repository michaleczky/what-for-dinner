#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lomtár-ablak tesztjei: törölt ügyek listája és visszaállítás.

Futtatás:
    /usr/bin/python3 -m unittest test_lomtar -v
"""

import unittest
from unittest import mock

from testcommon import GuiTestBase, app_module


class TestLomtarAblak(GuiTestBase):
    """Lomtár dialógus: visszaállítás a listából."""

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


if __name__ == "__main__":
    unittest.main()
