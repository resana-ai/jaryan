"""Unit and integration verification for scripts/backup-restore.sh.

Tests:
1. Shell syntax and LF line-endings
2. Backup creation with mock pg_dump
3. Checksum generation and SHA256 integrity check
4. AES-256-CBC encryption and decryption with OpenSSL
5. Backup listing and rotation
6. Database restoration flow with mock psql
"""

import os
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_REL_PATH = "scripts/backup-restore.sh"
SCRIPT_PATH = REPO_ROOT / "scripts" / "backup-restore.sh"


def to_posix_wsl(p: Path) -> str:
    s = p.resolve().as_posix()
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        return f"/mnt/{drive}{s[2:]}"
    return s


def test_script_exists_and_unix_lf():
    assert SCRIPT_PATH.is_file(), "backup-restore.sh must exist"
    content = SCRIPT_PATH.read_bytes()
    assert b"\r\n" not in content, "backup-restore.sh must have UNIX LF line endings"
    assert b"#!/bin/bash" in content, "backup-restore.sh must have bash shebang"


def test_script_help_command():
    res = subprocess.run(
        ["bash", SCRIPT_REL_PATH, "help"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert res.returncode == 0
    assert "Jaryan Database Backup and Restore Script" in res.stdout
    assert "Usage: backup-restore.sh" in res.stdout


def test_backup_encrypt_verify_restore_cycle():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        backup_dir = tmp_path / "backups"
        bin_dir = tmp_path / "mock_bin"
        bin_dir.mkdir(parents=True, exist_ok=True)

        # Create mock pg_dump that outputs valid SQL with pure LF line endings
        mock_pg_dump = bin_dir / "pg_dump"
        mock_pg_dump.write_bytes(
            b"""#!/bin/sh
while [ $# -gt 0 ]; do
    if [ "$1" = "-f" ]; then
        output_file="$2"
        shift 2
    else
        shift
    fi
done
mkdir -p "$(dirname "$output_file")"
cat << 'SQL' > "$output_file"
-- PostgreSQL 18 mock dump
CREATE TABLE IF NOT EXISTS job_postings (
    id UUID PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
INSERT INTO job_postings (id, title) VALUES ('00000000-0000-0000-0000-000000000001', 'Software Engineer');
SQL
echo "Mock pg_dump executed"
exit 0
"""
        )
        mock_pg_dump.chmod(0o755)

        # Create mock psql that logs executed SQL
        mock_psql = bin_dir / "psql"
        restored_log = tmp_path / "restored.sql"
        mock_psql.write_bytes(
            f"""#!/bin/sh
while [ $# -gt 0 ]; do
    if [ "$1" = "-f" ]; then
        cat "$2" > "{to_posix_wsl(restored_log)}"
        shift 2
    else
        shift
    fi
done
exit 0
""".encode()
        )
        mock_psql.chmod(0o755)

        b_dir = to_posix_wsl(backup_dir)
        p_dir = to_posix_wsl(bin_dir)
        base_env_cmd = (
            f'export PATH="{p_dir}:$PATH"; '
            f'export BACKUP_DIR="{b_dir}"; '
            f'export DATABASE_URL="postgresql://jaryan_user:secret_pass@localhost:5432/jaryan"; '
            f'export ENCRYPTION_ENABLED="true"; '
            f'export ENCRYPTION_KEY="TestSecretKey123!Safe"; '
        )

        # 1. Run backup
        res_backup = subprocess.run(
            ["bash", "-c", f"{base_env_cmd} bash {SCRIPT_REL_PATH} backup"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )
        assert res_backup.returncode == 0, f"Backup failed: {res_backup.stderr}\nStdout: {res_backup.stdout}"
        assert "Backup completed" in res_backup.stdout

        archive_dir = backup_dir / "archive"
        assert archive_dir.is_dir(), "archive directory should exist"
        enc_backups = list(archive_dir.glob("backup-*.tar.gz.enc"))
        assert len(enc_backups) == 1, f"Expected 1 encrypted backup, found: {enc_backups}"
        backup_file = enc_backups[0]
        backup_file_wsl = to_posix_wsl(backup_file)

        # 2. Run list
        res_list = subprocess.run(
            ["bash", "-c", f"{base_env_cmd} bash {SCRIPT_REL_PATH} list"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )
        assert res_list.returncode == 0
        assert backup_file.name in res_list.stdout

        # 3. Decrypt and verify
        res_decrypt = subprocess.run(
            ["bash", "-c", f"{base_env_cmd} bash {SCRIPT_REL_PATH} decrypt {backup_file_wsl}"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )
        assert res_decrypt.returncode == 0
        decrypted_tar = archive_dir / backup_file.name[:-4]
        assert decrypted_tar.is_file(), "Decrypted tar file should exist"
        decrypted_tar_wsl = to_posix_wsl(decrypted_tar)

        # 4. Verify integrity
        res_verify = subprocess.run(
            ["bash", "-c", f"{base_env_cmd} bash {SCRIPT_REL_PATH} verify {decrypted_tar_wsl}"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )
        assert res_verify.returncode == 0
        assert "Checksum generated" in res_verify.stdout or "verification passed" in res_verify.stdout

        # 5. Restore database
        res_restore = subprocess.run(
            ["bash", "-c", f"{base_env_cmd} bash {SCRIPT_REL_PATH} restore {backup_file_wsl}"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )
        assert res_restore.returncode == 0, f"Restore failed: {res_restore.stderr}\nStdout: {res_restore.stdout}"
        assert "Restore completed successfully" in res_restore.stdout
        assert restored_log.is_file(), "Restored SQL file should exist"
        restored_content = restored_log.read_text(encoding="utf-8")
        assert "PostgreSQL 18 mock dump" in restored_content
        assert "job_postings" in restored_content


def test_backup_rotation():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        backup_dir = tmp_path / "backups"
        archive_dir = backup_dir / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)

        old_file = archive_dir / "backup-all-20200101-000000.tar.gz"
        old_file.write_text("old backup content", encoding="utf-8")
        # Set file time to 100 days ago
        old_time = 100000000
        os.utime(old_file, (old_time, old_time))

        b_dir = to_posix_wsl(backup_dir)
        rotate_env_cmd = f'export BACKUP_DIR="{b_dir}"; ' f'export RETENTION_DAYS="30"; '

        res_rotate = subprocess.run(
            ["bash", "-c", f"{rotate_env_cmd} bash {SCRIPT_REL_PATH} rotate"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )
        assert res_rotate.returncode == 0
        assert "Deleted 1 old backup" in res_rotate.stdout
        assert not old_file.exists(), "Old backup should have been pruned"
