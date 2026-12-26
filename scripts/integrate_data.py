"""Build the shared people/research data layer in the integration database.

The four business systems remain the owners of their data.  This command only
copies a small, read-oriented projection into MySQL so the portal, knowledge
base and warning service can use the same person keys and provenance labels.

Default mode is a dry run.  Use ``--apply`` after checking the report:

    py scripts/integrate_data.py --dry-run
    py scripts/integrate_data.py --apply

Connection settings are shared with the crawler/import scripts:
IMPORT_DB_HOST, IMPORT_DB_PORT, IMPORT_DB_USER, IMPORT_DB_PASS, IMPORT_DB_NAME.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
PERSONNEL_XLSX = ROOT / "智慧人事系统" / "人事平台虚拟数据.xlsx"
RESEARCH_SQLITE = ROOT / "research_system" / "db.sqlite3"
TEACHING_SQLITE = ROOT / "教学系统" / "教学系统" / "backend" / "teaching_system_backend" / "db.sqlite3"

DB = {
    "host": os.getenv("IMPORT_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("IMPORT_DB_PORT", "3306")),
    "user": os.getenv("IMPORT_DB_USER", "root"),
    "password": os.getenv("IMPORT_DB_PASS", "root"),
    "database": os.getenv("IMPORT_DB_NAME", "zhhengguan_research"),
    "charset": "utf8mb4",
    "autocommit": False,
}

SOURCES = {
    "pspa_official": {
        "name": "学院官网教师名录",
        "kind": "website",
        "level": "A",
        "is_demo": 0,
        "authority": "学院官网公开页面，可对外引用",
    },
    "research_sqlite": {
        "name": "科研系统业务库快照",
        "kind": "business_system",
        "level": "C",
        "is_demo": 1,
        "authority": "业务系统快照，当前需业务负责人核验",
    },
    "teaching_sqlite": {
        "name": "教学系统业务库快照",
        "kind": "business_system",
        "level": "C",
        "is_demo": 1,
        "authority": "业务系统快照，当前需业务负责人核验",
    },
    "personnel_excel": {
        "name": "人事系统 Excel",
        "kind": "spreadsheet",
        "level": "D",
        "is_demo": 1,
        "authority": "当前文件名含“虚拟数据”，禁止当作真实人事数据",
    },
}


def normalize_name(value: Any) -> str:
    """Normalize a Chinese name without guessing aliases."""
    return re.sub(r"[\s·•.。·]", "", str(value or "")).strip()


def person_key(name: Any) -> str:
    """Return the canonical key used only for an unambiguous exact-name match."""
    normalized = normalize_name(name)
    return "p_" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]


def source_person_key(source_key: str, source_record_id: Any) -> str:
    """Return a source-scoped key when a name cannot be matched safely."""
    identity = f"{source_key}:{source_record_id}"
    return "p_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def now_text() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def connect():
    import pymysql

    return pymysql.connect(**DB)


def read_excel_people() -> list[dict[str, Any]]:
    if not PERSONNEL_XLSX.exists():
        return []
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("缺少 openpyxl，无法读取人事 Excel；请使用项目虚拟环境或安装依赖") from exc

    book = openpyxl.load_workbook(PERSONNEL_XLSX, read_only=True, data_only=True)
    if "教职工主表" not in book.sheetnames:
        raise RuntimeError("人事 Excel 缺少“教职工主表”工作表")
    sheet = book["教职工主表"]
    # This workbook currently declares an incorrect A:A used range.  In
    # read-only mode openpyxl trusts it unless the dimensions are reset.
    sheet.reset_dimensions()
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise RuntimeError("人事 Excel 的“教职工主表”为空")
    headers = [str(item or "").strip() for item in rows[0]]
    required = {"工号", "姓名"}
    missing = required.difference(headers)
    if missing:
        raise RuntimeError(f"人事 Excel 缺少必要字段：{', '.join(sorted(missing))}")
    output = []
    for row in rows[1:]:
        item = {headers[i]: row[i] if i < len(row) else None for i in range(len(headers))}
        name = normalize_name(item.get("姓名"))
        if name:
            output.append({
                "record_id": str(item.get("工号") or name),
                "name": name,
                "dept": str(item.get("部门") or item.get("所属部门") or "").strip(),
                "title": str(item.get("职称") or "").strip(),
            })
    return output


def read_sqlite_rows(path: Path, query: str) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query).fetchall()]
    except sqlite3.Error as exc:
        raise RuntimeError(f"无法读取 SQLite {path}: {exc}") from exc
    finally:
        connection.close()


def load_local_records() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return people, research projects and quality observations from local sources."""
    people: list[dict[str, Any]] = []
    projects: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    try:
        if not PERSONNEL_XLSX.exists():
            raise RuntimeError(f"人事 Excel 不存在：{PERSONNEL_XLSX}")
        for row in read_excel_people():
            people.append({"source": "personnel_excel", **row})
    except RuntimeError as exc:
        issues.append({"entity_type": "source", "entity_key": "personnel_excel", "issue_type": "source_unavailable", "severity": "error", "message": str(exc)})

    try:
        if not RESEARCH_SQLITE.exists():
            raise RuntimeError(f"科研 SQLite 不存在：{RESEARCH_SQLITE}")
        research_people = read_sqlite_rows(
            RESEARCH_SQLITE,
            "SELECT id, real_name, title, dept_id FROM api_user WHERE real_name IS NOT NULL",
        )
        research_projects = read_sqlite_rows(
            RESEARCH_SQLITE,
            "SELECT id, project_no, project_name, leader_id, project_type, fund_amount, "
            "start_date, end_date, status, subject, actual_progress FROM api_project",
        )
    except RuntimeError as exc:
        research_people = []
        research_projects = []
        issues.append({"entity_type": "source", "entity_key": "research_sqlite", "issue_type": "source_unavailable", "severity": "error", "message": str(exc)})
    for row in research_people:
        name = normalize_name(row.get("real_name"))
        if name:
            people.append({
                "source": "research_sqlite",
                "record_id": str(row.get("id")),
                "name": name,
                "dept": str(row.get("dept_id") or ""),
                "title": str(row.get("title") or ""),
            })

    for row in research_projects:
        projects.append({"source": "research_sqlite", "record_id": str(row.get("id")), **row})

    try:
        if not TEACHING_SQLITE.exists():
            raise RuntimeError(f"教学 SQLite 不存在：{TEACHING_SQLITE}")
        teaching_people = read_sqlite_rows(
            TEACHING_SQLITE,
            "SELECT teacher_no, name, gender, title FROM teacher_info",
        )
    except RuntimeError as exc:
        teaching_people = []
        issues.append({"entity_type": "source", "entity_key": "teaching_sqlite", "issue_type": "source_unavailable", "severity": "error", "message": str(exc)})
    for row in teaching_people:
        name = normalize_name(row.get("name"))
        if name:
            people.append({
                "source": "teaching_sqlite",
                "record_id": str(row.get("teacher_no") or name),
                "name": name,
                "dept": "",
                "title": str(row.get("title") or ""),
            })

    return people, projects, issues


def plan_person_matches(
    people: Iterable[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], str], list[dict[str, Any]]]:
    """Build auditable person groups without merging ambiguous same-name rows."""
    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for original in people:
        row = dict(original)
        row["name"] = normalize_name(row.get("name"))
        row["record_id"] = str(row.get("record_id") or "")
        if row["name"] and row["source"] in SOURCES:
            by_name[row["name"]].append(row)

    groups: list[dict[str, Any]] = []
    source_record_to_key: dict[tuple[str, str], str] = {}
    issues: list[dict[str, Any]] = []
    for name, rows in by_name.items():
        per_source = Counter(row["source"] for row in rows)
        ambiguous = any(count > 1 for count in per_source.values())
        if ambiguous:
            issues.append({
                "entity_type": "person",
                "entity_key": person_key(name),
                "issue_type": "ambiguous_same_name",
                "severity": "error",
                "message": f"姓名“{name}”在同一来源存在多条记录；已保持独立，禁止按姓名自动合并",
            })
            for row in rows:
                key = source_person_key(row["source"], row["record_id"])
                groups.append({"key": key, "name": name, "rows": [row], "ambiguous": True})
                source_record_to_key[(row["source"], row["record_id"])] = key
            continue

        key = person_key(name)
        groups.append({"key": key, "name": name, "rows": rows, "ambiguous": False})
        for row in rows:
            source_record_to_key[(row["source"], row["record_id"])] = key
        if len(rows) > 1:
            issues.append({
                "entity_type": "person",
                "entity_key": key,
                "issue_type": "exact_name_match_pending_confirmation",
                "severity": "warning",
                "message": f"姓名“{name}”在 {len(rows)} 个来源内均唯一，当前按精确姓名候选匹配；仍需用工号确认",
            })
    return groups, source_record_to_key, issues


def ensure_schema(cur) -> None:
    cur.execute("""
        CREATE TABLE IF NOT EXISTS zg_data_source (
            source_key VARCHAR(64) PRIMARY KEY,
            source_name VARCHAR(128) NOT NULL,
            source_kind VARCHAR(32) NOT NULL,
            authority_level CHAR(1) NOT NULL,
            is_demo TINYINT(1) NOT NULL DEFAULT 0,
            authority_note VARCHAR(255),
            last_seen_at DATETIME NULL,
            updated_at DATETIME NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS zg_sync_run (
            sync_run_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            started_at DATETIME NOT NULL,
            finished_at DATETIME NULL,
            mode VARCHAR(16) NOT NULL,
            people_count INT NOT NULL DEFAULT 0,
            project_count INT NOT NULL DEFAULT 0,
            issue_count INT NOT NULL DEFAULT 0,
            status VARCHAR(16) NOT NULL,
            error_message TEXT NULL,
            INDEX idx_sync_finished (finished_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS zg_person_master (
            person_key VARCHAR(32) PRIMARY KEY,
            display_name VARCHAR(100) NOT NULL,
            authoritative_source VARCHAR(64) NULL,
            authority_level CHAR(1) NULL,
            data_quality_status VARCHAR(24) NOT NULL DEFAULT 'needs_review',
            first_seen_at DATETIME NOT NULL,
            last_seen_at DATETIME NOT NULL,
            INDEX idx_person_name (display_name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS zg_person_source (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            person_key VARCHAR(32) NOT NULL,
            source_key VARCHAR(64) NOT NULL,
            source_record_id VARCHAR(128) NOT NULL,
            source_name VARCHAR(100) NOT NULL,
            source_dept VARCHAR(128),
            source_title VARCHAR(128),
            source_url VARCHAR(512),
            match_method VARCHAR(32) NOT NULL,
            is_demo TINYINT(1) NOT NULL DEFAULT 0,
            seen_at DATETIME NOT NULL,
            UNIQUE KEY uq_person_source (source_key, source_record_id),
            INDEX idx_person_source_key (person_key),
            CONSTRAINT fk_person_source_master FOREIGN KEY (person_key) REFERENCES zg_person_master(person_key)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS zg_research_project (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            source_key VARCHAR(64) NOT NULL,
            source_record_id VARCHAR(128) NOT NULL,
            project_no VARCHAR(100),
            project_name VARCHAR(255) NOT NULL,
            leader_person_key VARCHAR(32) NULL,
            project_type VARCHAR(64),
            fund_amount DECIMAL(16,2) NULL,
            start_date DATE NULL,
            end_date DATE NULL,
            status VARCHAR(32),
            subject VARCHAR(128),
            actual_progress INT NULL,
            authority_level CHAR(1) NOT NULL,
            is_demo TINYINT(1) NOT NULL DEFAULT 0,
            seen_at DATETIME NOT NULL,
            UNIQUE KEY uq_project_source (source_key, source_record_id),
            INDEX idx_project_leader (leader_person_key)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS zg_data_quality_issue (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            sync_run_id BIGINT NULL,
            entity_type VARCHAR(32) NOT NULL,
            entity_key VARCHAR(128) NOT NULL,
            issue_type VARCHAR(64) NOT NULL,
            severity VARCHAR(16) NOT NULL,
            message VARCHAR(500) NOT NULL,
            resolved_at DATETIME NULL,
            created_at DATETIME NOT NULL,
            INDEX idx_quality_open (resolved_at, severity),
            INDEX idx_quality_entity (entity_type, entity_key)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)


def upsert_source(cur, source_key: str, seen_at: str | None) -> None:
    source = SOURCES[source_key]
    updated_at = now_text()
    cur.execute(
        "INSERT INTO zg_data_source "
        "(source_key, source_name, source_kind, authority_level, is_demo, authority_note, last_seen_at, updated_at) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON DUPLICATE KEY UPDATE source_name=VALUES(source_name), source_kind=VALUES(source_kind), "
        "authority_level=VALUES(authority_level), is_demo=VALUES(is_demo), authority_note=VALUES(authority_note), "
        "last_seen_at=COALESCE(VALUES(last_seen_at), last_seen_at), updated_at=VALUES(updated_at)",
        (source_key, source["name"], source["kind"], source["level"], source["is_demo"], source["authority"], seen_at, updated_at),
    )


def import_records(cur, people: Iterable[dict[str, Any]], projects: Iterable[dict[str, Any]], issues: list[dict[str, Any]], run_id: int, seen_at: str) -> tuple[int, int, int]:
    people = list(people)
    projects = list(projects)
    groups, source_record_to_key, match_issues = plan_person_matches(people)
    issues.extend(match_issues)
    for source_key in SOURCES:
        source_seen_at = seen_at if any(row.get("source") == source_key for row in people + projects) else None
        upsert_source(cur, source_key, source_seen_at)

    # Official website rows are the only source allowed to mark a person as authoritative.
    for group in groups:
        key = group["key"]
        name = group["name"]
        rows = group["rows"]
        official = next((row for row in rows if row["source"] == "pspa_official"), None)
        best_row = min(rows, key=lambda row: (SOURCES[row["source"]]["level"], row["source"], row["record_id"]))
        level = SOURCES[best_row["source"]]["level"]
        quality = "ambiguous_name" if group["ambiguous"] else ("verified_official" if official else "needs_review")
        cur.execute(
            "INSERT INTO zg_person_master (person_key, display_name, authoritative_source, authority_level, data_quality_status, first_seen_at, last_seen_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE authoritative_source=COALESCE(VALUES(authoritative_source), authoritative_source), "
            "authority_level=COALESCE(VALUES(authority_level), authority_level), data_quality_status=VALUES(data_quality_status), last_seen_at=VALUES(last_seen_at)",
            (key, name, best_row["source"], level, quality, seen_at, seen_at),
        )
        for row in rows:
            source_key = row["source"]
            match_method = "source_record_id" if group["ambiguous"] or len(rows) == 1 else "exact_name_unique"
            cur.execute(
                "INSERT INTO zg_person_source (person_key, source_key, source_record_id, source_name, source_dept, source_title, source_url, match_method, is_demo, seen_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE source_name=VALUES(source_name), source_dept=VALUES(source_dept), source_title=VALUES(source_title), seen_at=VALUES(seen_at)",
                (key, source_key, row["record_id"], name, row.get("dept", ""), row.get("title", ""), row.get("url", ""), match_method, SOURCES[source_key]["is_demo"], seen_at),
            )

    for row in projects:
        source_key = row["source"]
        leader_key = source_record_to_key.get(("research_sqlite", str(row.get("leader_id") or "")))
        if row.get("leader_id") and not leader_key:
            issues.append({
                "entity_type": "project",
                "entity_key": f"{source_key}:{row['record_id']}",
                "issue_type": "leader_not_resolved",
                "severity": "warning",
                "message": f"项目负责人原始 ID {row['leader_id']} 无法关联到人员主数据",
            })
        cur.execute(
            "INSERT INTO zg_research_project (source_key, source_record_id, project_no, project_name, leader_person_key, project_type, fund_amount, start_date, end_date, status, subject, actual_progress, authority_level, is_demo, seen_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE project_name=VALUES(project_name), leader_person_key=VALUES(leader_person_key), project_type=VALUES(project_type), fund_amount=VALUES(fund_amount), status=VALUES(status), actual_progress=VALUES(actual_progress), seen_at=VALUES(seen_at)",
            (source_key, row["record_id"], row.get("project_no", ""), row.get("project_name") or "未命名项目", leader_key, row.get("project_type", ""), row.get("fund_amount"), row.get("start_date"), row.get("end_date"), row.get("status", ""), row.get("subject", ""), row.get("actual_progress"), SOURCES[source_key]["level"], SOURCES[source_key]["is_demo"], seen_at),
        )

    for issue in issues:
        cur.execute(
            "INSERT INTO zg_data_quality_issue (sync_run_id, entity_type, entity_key, issue_type, severity, message, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (run_id, issue["entity_type"], issue["entity_key"], issue["issue_type"], issue["severity"], issue["message"], seen_at),
        )
    return len(people), len(projects), len(issues)


def main() -> int:
    parser = argparse.ArgumentParser(description="同步人事、教学、科研和官网教师主数据到统一只读层")
    parser.add_argument("--apply", action="store_true", help="写入 MySQL；默认只做本地扫描")
    parser.add_argument("--dry-run", action="store_true", help="显式执行只读扫描（默认行为）")
    parser.add_argument("--skip-mysql", action="store_true", help="不读取官网 MySQL，只扫描本地 Excel/SQLite")
    args = parser.parse_args()

    people, projects, issues = load_local_records()
    if not args.skip_mysql:
        try:
            conn = connect()
            cur = conn.cursor()
            cur.execute("SELECT id, name, dept, title, url FROM api_pspa_teacher")
            for row in cur.fetchall():
                people.append({"source": "pspa_official", "record_id": str(row[0]), "name": normalize_name(row[1]), "dept": row[2] or "", "title": row[3] or "", "url": row[4] or ""})
            cur.close()
            conn.close()
        except Exception as exc:
            issues.append({"entity_type": "source", "entity_key": "pspa_official", "issue_type": "source_unavailable", "severity": "error", "message": f"官网教师表不可用：{exc}"})

    _, _, match_issues = plan_person_matches(people)
    all_preview_issues = issues + match_issues
    print(f"people={len(people)} projects={len(projects)} issues={len(all_preview_issues)}")
    print("authority levels: " + ", ".join(f"{level}={sum(1 for row in people if SOURCES.get(row.get('source'), {}).get('level') == level)}" for level in "ABCD"))
    issue_counts = Counter(issue["issue_type"] for issue in all_preview_issues)
    if issue_counts:
        print("quality issues: " + ", ".join(f"{kind}={count}" for kind, count in sorted(issue_counts.items())))
    if not args.apply:
        print("dry-run: 未写入数据库。确认来源分级和匹配问题后再加 --apply。")
        return 0

    try:
        conn = connect()
    except Exception as exc:
        print(f"apply failed: 无法连接统一 MySQL：{exc}", file=sys.stderr)
        return 1
    cur = conn.cursor()
    started = now_text()
    run_id = None
    try:
        ensure_schema(cur)
        conn.commit()
        cur.execute("INSERT INTO zg_sync_run (started_at, mode, status) VALUES (%s,%s,%s)", (started, "apply", "running"))
        run_id = cur.lastrowid
        conn.commit()
        people_count, project_count, issue_count = import_records(cur, people, projects, issues, run_id, started)
        cur.execute("UPDATE zg_sync_run SET finished_at=%s, people_count=%s, project_count=%s, issue_count=%s, status=%s WHERE sync_run_id=%s", (now_text(), people_count, project_count, issue_count, "success", run_id))
        conn.commit()
    except Exception as exc:
        conn.rollback()
        if run_id is not None:
            try:
                cur.execute(
                    "UPDATE zg_sync_run SET finished_at=%s, status=%s, error_message=%s WHERE sync_run_id=%s",
                    (now_text(), "failed", str(exc)[:4000], run_id),
                )
                conn.commit()
            except Exception:
                conn.rollback()
        print(f"apply failed: {exc}", file=sys.stderr)
        return 1
    finally:
        cur.close()
        conn.close()
    print("apply: 统一数据层同步完成。虚拟来源仍保留 D/C 标记，未被伪装为官网真实数据。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
