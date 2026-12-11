from careerpulse.export import export_xlsx
from careerpulse.models import Job, Unread
from careerpulse.scanner import ScanResult
from careerpulse.store import Store


def _res(titles):
    r = ScanResult()
    r.jobs = [Job(title=t, company="Acme", source="Infopark", sector="Infopark",
                  function="Marketing", level="Fresher", link="https://x/" + t) for t in titles]
    r.unread = [Unread("Firm A", "EdTech", "https://a", "The page took too long to load")]
    return r


def test_new_marker(tmp_path):
    st = Store(tmp_path / "t.sqlite3")
    s1 = st.save_scan(_res(["Marketing Intern", "Sales Executive"]))
    assert not any(j.is_new for j in st.jobs(s1))          # first scan only records
    s2 = st.save_scan(_res(["Marketing Intern", "HR Trainee"]))
    new = {j.title for j in st.jobs(s2) if j.is_new}
    assert new == {"HR Trainee"}
    assert st.unread(s2)[0].name == "Firm A"
    st.set("include_experienced", True)
    assert st.get("include_experienced") is True


def test_export(tmp_path):
    from openpyxl import load_workbook
    r = _res(["Marketing Intern"])
    p = tmp_path / "out.xlsx"
    export_xlsx(p, r.jobs, r.unread, "line")
    wb = load_workbook(p)
    assert wb.sheetnames == ["Opportunities", "Couldn't read", "Scan"]
    assert wb["Opportunities"]["B2"].value == "Marketing Intern"
    assert wb["Opportunities"]["K2"].hyperlink is not None
