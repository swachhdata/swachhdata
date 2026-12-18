import subprocess
import sys


def test_importing_text_module_does_not_download_nltk_data():
    # Regression: importing swachhdata.text used to call nltk.download('popular').
    code = (
        'import nltk\n'
        'def fail(*a, **k):\n'
        '    raise SystemExit("nltk.download called at import time")\n'
        'nltk.download = fail\n'
        'import swachhdata.text\n'
        'import swachhdata.utils, swachhdata.compose\n'
        'print("ok")\n'
    )
    result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'ok'


def test_public_api():
    import swachhdata.text as sdt
    for name in sdt.__all__:
        assert hasattr(sdt, name)
    assert 'Pipeline' in sdt.__all__
