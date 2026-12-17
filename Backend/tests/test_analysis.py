from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import BackgroundTasks, HTTPException

from app.models.job import Job
from app.services import analysis, github_service as gh, job_service as jobs


def test_report(client, headers):
    paths = ["README.md", "src/app.py", "tests/test_app.py", ".github/workflows/test.yaml"]
    tree = {"sha": "abc", "tree": [{"type": "blob", "path": p} for p in paths]}
    with patch.object(gh, "get_token", return_value="token"), patch.object(gh, "call_github", return_value=tree):
        report = client.get("/github/repos/o/r/analysis", headers=headers).json()
    assert report["source"] == 2 and report["indexed"] == 0
    assert sum(report["checks"].values()) == 3


def test_question(client, headers):
    chunk = SimpleNamespace(path="main.py", start_line=2, end_line=3)
    reply = SimpleNamespace(text="See [1]", usage_metadata={"total_tokens": 34})
    with patch.object(gh, "get_token", return_value="token"), patch.object(gh, "get_raw_file", return_value="skip\nhello\nworld"), \
         patch.object(analysis.code_index, "search_chunks", return_value=[chunk]), patch.object(analysis, "model") as model:
        model.invoke.return_value = reply
        job = client.post("/github/repos/o/r/ask", headers=headers, json={"question": "Where?"}).json()
        result = client.get(f"/jobs/{job['job_id']}", headers=headers).json()["result"]
    assert result["sources"] == ["main.py:2-3"]
    assert result["tokens"] == 34 and result["answer"] == "See [1]"


def test_revoked_access_blocks_search(client, headers):
    with patch.object(gh, "get_token", side_effect=HTTPException(403, "No access")), \
         patch.object(analysis.code_index, "search_chunks") as search:
        job = client.post("/github/repos/o/r/ask", headers=headers, json={"question": "Where?"}).json()
        assert client.get(f"/jobs/{job['job_id']}", headers=headers).json()["status"] == "failed"
        search.assert_not_called()


def test_duplicate_dispatch_and_late_result(db, user):
    job = jobs.start_job(db, user, BackgroundTasks(), "Indexing", "o/r", {})
    assert "result" not in job

    def timeout(session, *_):
        session.query(Job).filter_by(id=job["job_id"]).update({"status": "failed"})
        session.commit()
        return {"chunks": 9}

    with patch.object(jobs, "execute", side_effect=timeout) as work:
        jobs.run_job(job["job_id"])
        jobs.run_job(job["job_id"])
        work.assert_called_once()
    assert db.get(Job, job["job_id"]).status == "failed"


def test_queued_work_recovers(db, user):
    job = jobs.start_job(db, user, BackgroundTasks(), "Indexing", "o/r", {})
    stop = Mock()
    stop.is_set.side_effect = [False, False, True]
    with patch.object(jobs, "execute", return_value={"chunks": 7}):
        jobs.recover(stop)
    assert db.get(Job, job["job_id"]).result == {"chunks": 7}


def test_partial_accounts():
    user = SimpleNamespace(github_accounts=[SimpleNamespace(username=n, token=n) for n in ("old", "new")])
    unavailable = []
    with patch.object(gh, "get_account_repos", side_effect=[HTTPException(400), [{"id": 1, "updated_at": "today"}]]):
        assert gh.get_repos(user, unavailable)[0]["account"] == "new"
    assert unavailable == ["old"]


def test_long_pull_list():
    fetch = Mock(side_effect=[list(range(100))] * 6 + [[101]])
    assert len(list(gh.pages("t", "/repos/o/r/pulls?per_page=100", fetch))) == 601
    assert fetch.call_args.args[1].endswith("&page=7")


def test_backup_uses_explicit_database(tmp_path, monkeypatch):
    from pathlib import Path
    from backup import backup

    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    monkeypatch.setenv("BACKUP_DATABASE_URL", "postgresql://test:fake@localhost/testing")

    def command(args, env, **kwargs):
        assert env["PGDATABASE"] == "testing" and env["PGHOST"] == "localhost"
        assert all("fake" not in arg for arg in args)
        if args[0] == "pg_dump":
            Path(args[-1]).write_bytes(b"archive")

    with patch("backup.subprocess.run", side_effect=command) as run:
        assert backup().read_bytes() == b"archive"
        assert run.call_count == 2


def test_ask_without_index(client, headers):
    tree = {"sha": "abc", "tree": [{"path": name, "type": "blob", "size": 42}
                                   for name in ["README.md", "vendor/main.py", ".env"]]}
    with patch.object(gh, "get_token", return_value="token"), patch.object(gh, "call_github", return_value=tree), \
         patch.object(gh, "get_raw_file", return_value="Hello world") as read, patch.object(analysis, "model") as model, \
         patch.object(analysis.code_index, "embeddings") as embedding:
        model.invoke.return_value = SimpleNamespace(text="Hello [1]", usage_metadata={})
        job = client.post("/github/repos/o/r/ask", headers=headers, json={"question": "What is this?"}).json()
        result = client.get(f"/jobs/{job['job_id']}", headers=headers).json()["result"]
        assert result["mode"] == "github" and result["sources"] == ["README.md:1-1"]
        embedding.embed_query.assert_not_called()
        read.assert_called_once_with("token", "o/r", "README.md", "abc")
