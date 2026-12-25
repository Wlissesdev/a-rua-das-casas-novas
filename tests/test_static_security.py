import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StaticSecurityTests(unittest.TestCase):
    def test_engine_does_not_execute_shell_commands(self):
        for path in (ROOT / 'engine').glob('*.py'):
            content = path.read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'shell\s*=\s*True', content), str(path))

    def test_colab_notebook_has_no_literal_provider_tokens(self):
        notebook = json.loads((ROOT / 'render_colab.ipynb').read_text(encoding='utf-8'))
        source = '\n'.join(
            ''.join(cell.get('source', []))
            for cell in notebook.get('cells', [])
            if cell.get('cell_type') == 'code'
        )
        for marker in ('ELEVENLABS_API_KEY', 'xi-api-key', 'sk-', 'OPENAI_API_KEY'):
            self.assertNotIn(marker, source)


if __name__ == '__main__':
    unittest.main()
