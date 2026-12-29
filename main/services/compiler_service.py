import logging
import time
from urllib.parse import urlparse

import requests
from django.conf import settings


logger = logging.getLogger(__name__)

ONLINE_COMPILERS = {
    'python': {
        'name': 'Python',
        'mode': 'python',
        'language_id': 92,
        'initial_code': 'print("Salom, dunyo!")',
    },
    'cpp': {
        'name': 'C++',
        'mode': 'c_cpp',
        'language_id': 54,
        'initial_code': (
            '#include <iostream>\n\n'
            'using namespace std;\n\n'
            'int main() {\n'
            '    cout << "Salom, dunyo!";\n'
            '    return 0;\n'
            '}'
        ),
    },
    'java': {
        'name': 'Java',
        'mode': 'java',
        'language_id': 62,
        'initial_code': (
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        System.out.println("Salom, dunyo!");\n'
            '    }\n'
            '}'
        ),
    },
}


class CompilerServiceError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


def run_compiler(language, source_code, stdin):
    compiler = ONLINE_COMPILERS.get(language)
    if compiler is None:
        raise CompilerServiceError('Noma’lum dasturlash tili.', 404)

    api_url = settings.JUDGE0_API_URL
    if not api_url:
        raise CompilerServiceError(
            'Compiler xizmati sozlanmagan (JUDGE0_API_URL).',
            503,
        )

    headers = {'Accept': 'application/json'}
    if settings.JUDGE0_API_KEY:
        headers['X-RapidAPI-Key'] = settings.JUDGE0_API_KEY
        hostname = urlparse(api_url).hostname
        if hostname and hostname.endswith('.rapidapi.com'):
            headers['X-RapidAPI-Host'] = hostname

    try:
        for attempt in range(3):
            response = requests.post(
                f'{api_url}/submissions',
                params={
                    'base64_encoded': 'false',
                    'wait': 'true',
                },
                json={
                    'source_code': source_code,
                    'language_id': compiler['language_id'],
                    'stdin': stdin,
                    'cpu_time_limit': 2,
                    'wall_time_limit': 5,
                    'memory_limit': 256000,
                },
                headers=headers,
                timeout=(3, 30),
            )
            if response.status_code not in (502, 503, 504) or attempt == 2:
                break
            time.sleep(1)
        response.raise_for_status()
    except requests.Timeout as error:
        logger.warning('Judge0 request timed out for %s.', language)
        raise CompilerServiceError(
            'Compiler javobi vaqtida kelmadi.',
            504,
        ) from error
    except requests.HTTPError as error:
        response_status = (
            error.response.status_code
            if error.response is not None
            else None
        )
        logger.warning(
            'Judge0 returned HTTP %s for %s.',
            response_status,
            language,
        )
        if response_status in (401, 403):
            message = (
                'Compiler xizmati ruxsat bermadi. '
                'JUDGE0_API_KEY va JUDGE0_API_URL sozlamalarini tekshiring.'
            )
        elif response_status == 429:
            message = 'Compiler xizmatining so‘rovlar limiti tugadi.'
        elif response_status in (502, 503, 504):
            message = (
                'Compiler serveri vaqtincha ishlamayapti. '
                'Birozdan so‘ng qayta urinib ko‘ring yoki '
                'JUDGE0_API_URL ni o‘z Judge0 serveringizga almashtiring.'
            )
        else:
            message = (
                f'Compiler xizmati HTTP {response_status} xatosini qaytardi.'
            )
        raise CompilerServiceError(message, 502) from error
    except requests.ConnectionError as error:
        logger.exception('Could not connect to Judge0 for %s.', language)
        raise CompilerServiceError(
            'Compiler serveriga ulanib bo‘lmadi. '
            'JUDGE0_API_URL manzili va server internet aloqasini tekshiring.',
            502,
        ) from error
    except requests.RequestException as error:
        logger.exception('Judge0 request failed for %s.', language)
        raise CompilerServiceError(
            'Compiler xizmatiga so‘rov yuborib bo‘lmadi.',
            502,
        ) from error

    try:
        result = response.json()
    except ValueError as error:
        raise CompilerServiceError(
            'Compiler xizmati noto‘g‘ri javob qaytardi.',
            502,
        ) from error

    if not isinstance(result, dict):
        raise CompilerServiceError(
            'Compiler xizmati noto‘g‘ri javob qaytardi.',
            502,
        )

    status = result.get('status')
    return {
        'stdout': result.get('stdout') or '',
        'stderr': result.get('stderr') or '',
        'compile_output': result.get('compile_output') or '',
        'status': (
            status.get('description', '')
            if isinstance(status, dict)
            else ''
        ),
        'time': result.get('time'),
        'memory': result.get('memory'),
    }
