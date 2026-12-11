import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_window_opens(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("CAREERPULSE_DATA_DIR", str(tmp_path))
    from PySide6.QtWidgets import QApplication
    from careerpulse.gui import MainWindow
    from careerpulse.models import Job
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w._show([Job("Marketing Intern", "Acme", "Infopark", "Infopark", function="Marketing", level="Internship"),
             Job("Sales Manager", "Acme", "Infopark", "Infopark", function="Sales & business development",
                 level="Experienced")], [])
    assert w.proxy.rowCount() == 1            # experienced hidden by default
    w.experienced.setChecked(True)
    assert w.proxy.rowCount() == 2
    w.search.setText("intern")
    assert w.proxy.rowCount() == 1
    w.close()
