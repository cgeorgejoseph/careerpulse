"""Export the current results to an Excel workbook."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
HEAD_FONT = Font(bold=True, color="FFFFFF")
LINK_FONT = Font(color="0563C1", underline="single")


def _sheet(ws, headers, rows, widths, link_col=None):
    ws.append(headers)
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill, cell.font = HEAD_FILL, HEAD_FONT
        cell.alignment = Alignment(vertical="center")
    for r in rows:
        ws.append(r)
    if link_col is not None:
        for i in range(2, ws.max_row + 1):
            cell = ws.cell(row=i, column=link_col)
            if cell.value and str(cell.value).startswith("http"):
                cell.hyperlink = cell.value
                cell.font = LINK_FONT
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions


def export_xlsx(path, jobs, unread, scan_line=""):
    wb = Workbook()
    ws = wb.active
    ws.title = "Opportunities"
    _sheet(ws, ["New", "Job title", "Company", "Sector or park", "Source", "Function", "Level",
                "Experience asked", "Posted", "Closing", "Link"],
           [["New" if j.is_new else "", j.title, j.company, j.sector, j.source, j.function, j.level,
             j.experience, j.posted, j.closing, j.link] for j in jobs],
           [6, 45, 32, 26, 12, 26, 14, 22, 11, 11, 60], link_col=11)
    ws2 = wb.create_sheet("Couldn't read")
    _sheet(ws2, ["Firm or portal", "Sector", "Link", "Reason"],
           [[u.name, u.sector, u.link, u.reason] for u in unread], [34, 28, 60, 70], link_col=3)
    if scan_line:
        ws3 = wb.create_sheet("Scan")
        ws3.append([scan_line])
        ws3.column_dimensions["A"].width = 120
    wb.save(path)
