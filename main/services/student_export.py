from html import escape
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile


_MAIN_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
_REL_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_PKG_REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
_CONTENT_NS = 'http://schemas.openxmlformats.org/package/2006/content-types'
_HEADERS = (
    'ID',
    'Ismi',
    'Familiyasi',
    'Username',
    'Email',
    'Sinf',
    'To‘garak a’zolari',
)


def _column_name(index):
    name = ''
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def _cell(reference, value):
    return (
        f'<c r="{reference}" t="inlineStr"><is><t xml:space="preserve">'
        f'{escape(str(value or ""))}</t></is></c>'
    )


def build_excel_workbook(headers, rows, sheet_name):
    sheet_rows = []
    for row_number, row in enumerate((tuple(headers), *rows), start=1):
        cells = ''.join(
            _cell(f'{_column_name(column)}{row_number}', value)
            for column, value in enumerate(row, start=1)
        )
        sheet_rows.append(f'<row r="{row_number}">{cells}</row>')

    worksheet = (
        f'<worksheet xmlns="{_MAIN_NS}"><sheetData>'
        f'{"".join(sheet_rows)}</sheetData></worksheet>'
    )
    workbook = (
        f'<workbook xmlns="{_MAIN_NS}" xmlns:r="{_REL_NS}">'
        f'<sheets><sheet name="{escape(sheet_name)}" '
        'sheetId="1" r:id="rId1"/>'
        '</sheets></workbook>'
    )
    content_types = (
        f'<Types xmlns="{_CONTENT_NS}">'
        '<Default Extension="rels" ContentType="application/'
        'vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/'
        'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/'
        'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    package_relationships = (
        f'<Relationships xmlns="{_PKG_REL_NS}"><Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_relationships = (
        f'<Relationships xmlns="{_PKG_REL_NS}"><Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )

    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', content_types)
        archive.writestr('_rels/.rels', package_relationships)
        archive.writestr('xl/workbook.xml', workbook)
        archive.writestr(
            'xl/_rels/workbook.xml.rels',
            workbook_relationships,
        )
        archive.writestr('xl/worksheets/sheet1.xml', worksheet)
    return output.getvalue()


def build_students_workbook(rows):
    return build_excel_workbook(_HEADERS, rows, 'Talabalar')
