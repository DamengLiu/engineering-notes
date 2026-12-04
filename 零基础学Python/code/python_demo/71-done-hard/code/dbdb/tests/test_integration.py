import os
import os.path
import shutil
import subprocess
import sys
import tempfile

CODE_DIR = os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))

sys.path.insert(0, CODE_DIR)
# ↑ 仅为让 `python dbdb/tests/test_integration.py` 直接运行时能 import dbdb

import pytest

import dbdb
import dbdb.tool


class TestDatabase(object):
    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.new_tempfile_name = os.path.join(self.temp_dir, 'new.db')
        self.tempfile_name = os.path.join(self.temp_dir, 'exisitng.db')
        open(self.tempfile_name, 'w').close()

    def teardown_method(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_new_database_file(self):
        db = dbdb.connect(self.new_tempfile_name)
        db['a'] = 'aye'
        db.commit()
        db.close()

    def test_persistence(self):
        db = dbdb.connect(self.tempfile_name)
        db['b'] = 'bee'
        db['a'] = 'aye'
        db['c'] = 'see'
        db.commit()
        db['d'] = 'dee'
        assert len(db) == 4
        db.close()
        db = dbdb.connect(self.tempfile_name)
        assert db['a'] == 'aye'
        assert db['b'] == 'bee'
        assert db['c'] == 'see'
        with pytest.raises(KeyError):
            db['d']
        assert len(db) == 3
        db.close()


class TestTool(object):
    def setup_method(self):
        with tempfile.NamedTemporaryFile(delete=False) as temp_f:
            self.tempfile_name = temp_f.name

    def teardown_method(self):
        os.remove(self.tempfile_name)

    def _tool(self, *args):
        # 用当前解释器而不是字面量 'python'（PATH 里可能是别的版本），
        # 并把工作目录切到 code/，否则子进程 import 不到 dbdb 包。
        return subprocess.check_output(
            [sys.executable, '-m', 'dbdb.tool', self.tempfile_name] + list(args),
            stderr=subprocess.STDOUT,
            cwd=CODE_DIR,
        )

    def test_get_non_existent(self):
        self._tool('set', 'a', b'b')
        self._tool('delete', 'a')
        with pytest.raises(subprocess.CalledProcessError) as raised:
            self._tool('get', 'a')
        assert raised.value.returncode == dbdb.tool.BAD_KEY

    def test_tool(self):
        expected = b'b'
        self._tool('set', 'a', expected)
        actual = self._tool('get', 'a')
        assert actual == expected


if __name__ == '__main__':
    sys.exit(pytest.main([os.path.abspath(__file__), '-v']))
