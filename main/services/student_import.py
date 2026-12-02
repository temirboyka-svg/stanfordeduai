import posixpath
import re
import zipfile
from xml.etree import ElementTree


_MAIN_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
_REL_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_PKG_REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
_MAX_UPLOAD_SIZE = 10 * 1024 * 1024
_MAX_UNCOMPRESSED_SIZE = 32 * 1024 * 1024
_COLUMN_RE = re.compile(r'^([A-Z]+)')
_HEADERS = {
    'username': 'username',
    'login': 'username',
    'foydalanuvchi': 'username',
    'ism': 'first_name',
    'ismi': 'first_name',
    'first_name': 'first_name',
    'firstname': 'first_name',
    'familiya': 'last_name',
    'familiyasi': 'last_name',
    'familya': 'last_name',
    'last_name': 'last_name',
    'lastname': 'last_name',
    'email': 'email',
    'e_pochta': 'email',
    'sinf': 'class_name',
    'sinf_nomi': 'class_name',
    'class': 'class_name',
    'class_name': 'class_name',
    'to‘garak_a’zolari': 'club_memberships',
    "to'garak_a'zolari": 'club_memberships',
    'togar_azolari': 'club_memberships',
    'togarak_azolari': 'club_memberships',
    'club_memberships': 'club_memberships',
    'password': 'password',
    'parol': 'password',
}


def _read_xml(archive, path):
    try:
        return ElementTree.fromstring(archive.read(path))
    except (
        KeyError,
        ElementTree.ParseError,
        RuntimeError,
        zipfile.BadZipFile,
    ) as error:
        raise ValueError('Excel faylining tuzilmasini o‘qib bo‘lmadi.') from error


def _column_index(reference):
    match = _COLUMN_RE.match(reference or '')
    if not match:
        return None

    index = 0
    for character in match.group(1):
        index = index * 26 + ord(character) - ord('A') + 1
    return index - 1


def _cell_value(cell, shared_strings):
    cell_type = cell.get('t')
    if cell_type == 'inlineStr':
        return ''.join(
            node.text or ''
            for node in cell.findall('.//{%s}t' % _MAIN_NS)
        )

    value = cell.find('{%s}v' % _MAIN_NS)
    if value is None or value.text is None:
        return ''
    if cell_type == 's':
        try:
            return shared_strings[int(value.text)]
        except (ValueError, IndexError):
            raise ValueError('Excel faylida noto‘g‘ri matn qiymati bor.')
    return value.text


def read_student_rows(upload):
    if upload.size > _MAX_UPLOAD_SIZE:
        raise ValueError('Excel fayl hajmi 10 MB dan oshmasligi kerak.')
    if not upload.name.lower().endswith('.xlsx'):
        raise ValueError('Faqat .xlsx formatidagi Excel fayl qabul qilinadi.')

    try:
        archive = zipfile.ZipFile(upload)
    except zipfile.BadZipFile as error:
        raise ValueError('Yuklangan fayl yaroqli .xlsx fayl emas.') from error

    with archive:
        members = archive.infolist()
        if sum(member.file_size for member in members) > _MAX_UNCOMPRESSED_SIZE:
            raise ValueError('Excel fayl ichidagi ma’lumot hajmi juda katta.')

        workbook = _read_xml(archive, 'xl/workbook.xml')
        first_sheet = workbook.find('.//{%s}sheet' % _MAIN_NS)
        if first_sheet is None:
            raise ValueError('Excel faylida varaq topilmadi.')

        relationship_id = first_sheet.get('{%s}id' % _REL_NS)
        relationships = _read_xml(archive, 'xl/_rels/workbook.xml.rels')
        target = next(
            (
                item.get('Target')
                for item in relationships.findall(
                    '{%s}Relationship' % _PKG_REL_NS
                )
                if item.get('Id') == relationship_id
            ),
            None,
        )
        if not target:
            raise ValueError('Excel faylida birinchi varaq topilmadi.')

        sheet_path = posixpath.normpath(
            target.lstrip('/') if target.startswith('/')
            else posixpath.join('xl', target)
        )
        if not sheet_path.startswith('xl/'):
            raise ValueError('Excel faylining varaq manzili noto‘g‘ri.')

        shared_strings = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            strings_root = _read_xml(archive, 'xl/sharedStrings.xml')
            shared_strings = [
                ''.join(
                    node.text or ''
                    for node in item.findall('.//{%s}t' % _MAIN_NS)
                )
                for item in strings_root.findall('{%s}si' % _MAIN_NS)
            ]

        sheet = _read_xml(archive, sheet_path)
        rows = sheet.findall('.//{%s}sheetData/{%s}row' % (
            _MAIN_NS,
            _MAIN_NS,
        ))
        if not rows:
            raise ValueError('Excel faylida ma’lumot qatorlari yo‘q.')

        def values_for(row):
            values = {}
            for cell in row.findall('{%s}c' % _MAIN_NS):
                index = _column_index(cell.get('r'))
                if index is not None:
                    values[index] = _cell_value(cell, shared_strings).strip()
            return values

        header_values = values_for(rows[0])
        headers = {
            index: _HEADERS.get(value.strip().lower().replace(' ', '_'))
            for index, value in header_values.items()
        }
        mapped_headers = {
            field for field in headers.values() if field
        }
        missing_headers = {'username', 'first_name', 'last_name'} - mapped_headers
        if missing_headers:
            raise ValueError(
                'Birinchi qatorda Username, Ism va Familiya ustunlari '
                'bo‘lishi kerak.'
            )

        result = []
        for row_number, row in enumerate(rows[1:], start=2):
            cell_values = values_for(row)
            record = {
                field: cell_values.get(index, '').strip()
                for index, field in headers.items()
                if field
            }
            if not any(record.values()):
                continue
            for field in ('username', 'first_name', 'last_name'):
                if not record.get(field):
                    raise ValueError(
                        f'{row_number}-qatorda {field} maydoni bo‘sh.'
                    )
            field_limits = {
                'username': 150,
                'first_name': 150,
                'last_name': 150,
                'email': 254,
                'class_name': 100,
            }
            for field, limit in field_limits.items():
                if len(record.get(field, '')) > limit:
                    raise ValueError(
                        f'{row_number}-qatordagi {field} {limit} belgidan '
                        'oshmasligi kerak.'
                    )
            record['row_number'] = row_number
            result.append(record)

        return result
