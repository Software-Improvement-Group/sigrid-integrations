from functools import singledispatch
from typing import List

from openpyxl.reader.excel import load_workbook
from openpyxl import Workbook


@singledispatch
def parseType(inp):
    return inp


@parseType.register
def parseTypeStr(inp: list):
    if len(inp) == 0:
        return "[]"
    else:
        return '[\'' + "\', \'".join(inp) + "\']"


def set_up_worksheet(xlsx_file):
    wb = load_workbook(xlsx_file)
    wb.active = 0
    header_row = [x.value for x in wb.active[1]]
    rows = wb.active.rows
    next(rows)
    return header_row, rows


def create_template_from_array(header_row: List[str], output_file: str):
    wb = Workbook()
    mainsheet = wb.active
    mainsheet.title = f'system_data'
    mainsheet.append(header_row)
    wb.save(output_file)
    wb.close()

