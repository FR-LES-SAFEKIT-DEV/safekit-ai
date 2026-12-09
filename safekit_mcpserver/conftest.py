# Copyright 2026 Eviden
import os
import subprocess
import sys
import tempfile


def pytest_configure(config):
    """Change working directory to a temporary directory for the test session."""
    tmpdir = tempfile.mkdtemp(prefix="safekit_tests_")
    config._original_cwd = os.getcwd()
    config._test_tmpdir = tmpdir
    print(f"Changing working directory to temporary directory: {tmpdir}")
    os.chdir(tmpdir)


def pytest_sessionstart(session):
    """Initialize the test server against an isolated Chroma database."""
    original_argv = sys.argv
    try:
        sys.argv = [original_argv[0], "--chromadb-path", os.path.join(session.config._test_tmpdir, "chroma_db")]
        from safekit_mcpserver.mcpserver import _database
        session.config._test_database = _database
    finally:
        sys.argv = original_argv


def pytest_unconfigure(config):
    """Restore original working directory after tests."""
    import shutil

    original = getattr(config, "_original_cwd", None)
    tmpdir = getattr(config, "_test_tmpdir", None)
    database = getattr(config, "_test_database", None)

    if database is not None:
        with database.access() as client:
            client.close()

    # Copy report.html from temp directory to working directory before cleanup
    if tmpdir:
        report_src = os.path.join(tmpdir, "reports", "report.html")
        if os.path.isfile(report_src):
            report_dst = os.path.join(os.path.dirname(__file__), "reports", "report.html")
            os.makedirs(os.path.dirname(report_dst), exist_ok=True)
            shutil.copy2(report_src, report_dst)
            print(f"Copied report.html to {report_dst}")

    if original:
        os.chdir(original)
    # Clean up temp dir
    if tmpdir and os.path.isdir(tmpdir):
        print(f"Cleaning up temporary directory: {tmpdir}")
        shutil.rmtree(tmpdir, ignore_errors=True)


def pytest_sessionfinish(session, exitstatus):
    report = os.path.join(os.path.dirname(__file__), "reports", "report.html")
    if os.path.exists(report):
        if sys.platform == "win32":
            os.startfile(report)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", report])
        else:
            subprocess.Popen(["xdg-open", report])
