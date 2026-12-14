import sys

from eps2pdf import converter


def test_windows_default_install_picks_newest(tmp_path, monkeypatch):
    for ver in ("gs9.56.1", "gs10.02.1", "gs10.4.0"):
        exe = tmp_path / "gs" / ver / "bin" / "gswin64c.exe"
        exe.parent.mkdir(parents=True)
        exe.write_text("")
    monkeypatch.setattr(sys, "platform", "win32")
    for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        monkeypatch.delenv(env, raising=False)
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    found = converter._default_install_locations()
    assert found[0].parent.parent.name == "gs10.4.0"


def test_falls_back_to_install_location(tmp_path, monkeypatch):
    fake = tmp_path / "gswin64c.exe"
    fake.write_text("")
    monkeypatch.setenv("PATH", "")
    monkeypatch.delenv("EPS2PDF_GS", raising=False)
    monkeypatch.setattr(converter, "_default_install_locations", lambda: [fake])
    assert converter.find_ghostscript() == str(fake)
