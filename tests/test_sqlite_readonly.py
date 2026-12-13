import sqlite3

import pytest

from mcp_sqlite_readonly import QueryBlockedError, ReadonlySqlite, validate_query
from mcp_sqlite_readonly.cli import main


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "app.db"
    conn = sqlite3.connect(path)
    conn.execute("create table items(id integer, name text)")
    conn.executemany("insert into items values(?,?)", [(i, f"item-{i}") for i in range(10)])
    conn.commit()
    conn.close()
    return path


def test_query_and_cap(db):
    store = ReadonlySqlite(db, max_rows=3)
    result = store.query("select id, name from items order by id")
    assert len(result["rows"]) == 3
    assert result["truncated"] is True


def test_write_blocked(db):
    for sql in ["delete from items", "update items set name='x'", "select 1; drop table items"]:
        with pytest.raises(QueryBlockedError):
            validate_query(sql)


def test_parameters(db):
    result = ReadonlySqlite(db).query("select name from items where id=?", parameters=(2,))
    assert result["rows"] == [{"name": "item-2"}]


def test_cli_query(db, capsys):
    assert main(["query", "select count(*) as n from items", "--database", str(db)]) == 0
    assert '"n": 10' in capsys.readouterr().out
