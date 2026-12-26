#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从仓库 data/ 原始资料生成可审查的科研论文、教师教育背景导入 CSV。

运行位置：仓库根目录
命令：python research_system/scripts/prepare_research_import.py

本脚本只读取原始资料并生成 staging CSV 和 QA 报告，不写入 Django 数据库。
"""

import csv
import hashlib
import io
import json
import re
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "research_system" / "data_import"

# 先尝试 Unicode 编码，再尝试 Windows 中文环境常见编码。
# GB18030 是 GBK 的超集，通常也能读取 GBK 文件。
TEXT_ENCODINGS = (
    "utf-8-sig",
    "utf-8",
    "gb18030",
    "gbk",
    "utf-16",
    "utf-16-le",
    "utf-16-be",
)


def read_text_with_fallback(path):
    """
    以多种常见编码读取文本文件。

    返回：(文本内容, 实际使用的编码)。
    不使用 errors='ignore'，避免静默丢失中文字符。
    """
    path = Path(path)

    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"无法读取文件：{path}\n原因：{exc}") from exc

    if not raw:
        return "", "empty"

    # BOM 能可靠标识部分 UTF 编码，优先处理。
    if raw.startswith(b"\xef\xbb\xbf"):
        candidates = ("utf-8-sig",) + tuple(
            enc for enc in TEXT_ENCODINGS if enc != "utf-8-sig"
        )
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        candidates = ("utf-16",) + tuple(
            enc for enc in TEXT_ENCODINGS if enc != "utf-16"
        )
    else:
        candidates = TEXT_ENCODINGS

    tried = []
    for encoding in candidates:
        if encoding in tried:
            continue
        tried.append(encoding)
        try:
            return raw.decode(encoding), encoding
        except (UnicodeDecodeError, UnicodeError):
            continue

    tried_text = ", ".join(tried)
    raise UnicodeError(
        f"无法识别文件编码：{path}\n"
        f"已尝试编码：{tried_text}\n"
        "请确认文件不是损坏文件，或使用文本编辑器另存为 UTF-8。"
    )


def norm_text(value):
    value = (value or "").strip().casefold()
    return re.sub(
        r"[\s\u3000\u00a0，,。；;：:、“”‘’（）()《》<>—\-…·]+",
        "",
        value,
    )


def split_author_title(raw):
    raw = (raw or "").strip()
    raw = re.sub(r"^\[论文\]\s*", "", raw)

    # 仅把前 120 字符内的首个中英文冒号视为“作者：标题”分界。
    match = re.match(r"^(.{1,120}?)[：:]\s*(.+)$", raw)
    if match:
        return match.group(1).strip(), match.group(2).strip()

    return "", raw


def read_official_index(path):
    """读取官网论文索引 TSV；该文件没有表头，第一行也是有效数据。"""
    rows = []
    content, encoding = read_text_with_fallback(path)

    for line_no, line in enumerate(content.splitlines(), 1):
        if not line.strip():
            continue

        parts = line.split("\t", 3)
        if len(parts) < 2:
            continue

        index = parts[0].strip()
        raw_title = parts[1].strip()
        publish_date = parts[2].strip() if len(parts) > 2 else ""
        official_url = parts[3].strip() if len(parts) > 3 else ""
        authors, title = split_author_title(raw_title)

        rows.append(
            {
                "official_index": index,
                "title": title,
                "authors_raw": authors,
                "publish_date": publish_date,
                "official_url": official_url,
                "source": "官网索引",
                "source_line": line_no,
            }
        )

    print(f"[读取] 官网论文索引：{len(rows)} 条，编码：{encoding}")
    return rows


def read_full_papers(path):
    """读取官网论文全文/摘要 CSV；该文件按首行表头解析。"""
    rows = []
    content, encoding = read_text_with_fallback(path)

    if not content.strip():
        print(f"[警告] 全文摘要文件为空：{path}")
        return rows

    reader = csv.DictReader(io.StringIO(content, newline=""))

    required_columns = {"标题"}
    actual_columns = set(reader.fieldnames or [])
    missing_columns = required_columns - actual_columns
    if missing_columns:
        raise ValueError(
            f"全文摘要 CSV 未找到必要字段：{sorted(missing_columns)}\n"
            f"实际表头：{reader.fieldnames}\n"
            f"文件：{path}\n"
            "请检查该文件是否为逗号分隔 CSV，或表头名称是否发生变化。"
        )

    for line_no, row in enumerate(reader, 2):
        raw_title = row.get("标题", "") or ""
        authors, title = split_author_title(raw_title)

        rows.append(
            {
                "title": title,
                "authors_raw": authors,
                "abstract": (row.get("摘要") or "").strip(),
                "keywords": (row.get("关键词") or "").strip(),
                "funding": (row.get("资金来源") or "").strip(),
                "doi": (row.get("DOI") or "").strip(),
                "journal": (row.get("原文刊载于") or "").strip(),
                "cnki_url": (row.get("原文链接") or "").strip(),
                "source": "论文全文摘要表",
                "source_line": line_no,
            }
        )

    print(f"[读取] 论文全文摘要表：{len(rows)} 条，编码：{encoding}")
    return rows


def read_cnki(path):
    """读取知网学院检索 TSV；该文件没有表头，第一行也是有效数据。"""
    rows = []
    content, encoding = read_text_with_fallback(path)

    for line_no, line in enumerate(content.splitlines(), 1):
        if not line.strip():
            continue

        parts = line.split("\t", 4)
        if len(parts) < 2:
            continue

        rows.append(
            {
                "title": parts[1].strip(),
                "authors_raw": parts[2].strip() if len(parts) > 2 else "",
                "journal": parts[3].strip() if len(parts) > 3 else "",
                "publish_date": parts[4].strip() if len(parts) > 4 else "",
                "source": "知网学院检索",
                "source_line": line_no,
            }
        )

    print(f"[读取] 知网学院检索：{len(rows)} 条，编码：{encoding}")
    return rows


def merge_papers(official, full, cnki):
    """
    合并三类论文来源。

    官网索引作为主记录；
    全文摘要表按标题精确匹配，必要时进行唯一前缀匹配；
    知网记录按标题精确匹配补充，不能匹配的记录仍单独保留。
    """
    full_by_key = defaultdict(list)
    for row in full:
        full_by_key[norm_text(row["title"])].append(row)

    used_full = set()
    records = []

    for item in official:
        key = norm_text(item["title"])
        record = dict(item)
        matches = full_by_key.get(key, [])

        if not matches and len(key) >= 18:
            prefix_matches = []
            for full_row in full:
                full_key = norm_text(full_row["title"])
                if full_key.startswith(key) or key.startswith(full_key):
                    prefix_matches.append(full_row)

            if len(prefix_matches) == 1:
                matches = prefix_matches

        if matches:
            # 同标题多行不直接拼接为多篇；保留首条完整记录，
            # 其余记录仍会在后续 QA 抽样中体现来源数据总量。
            full_row = matches[0]
            used_full.add(id(full_row))

            for field in (
                "abstract",
                "keywords",
                "funding",
                "doi",
                "journal",
                "cnki_url",
            ):
                if full_row.get(field):
                    record[field] = full_row[field]

            if full_row.get("authors_raw") and not record.get("authors_raw"):
                record["authors_raw"] = full_row["authors_raw"]

            record["source"] = "官网索引+论文全文摘要表"

        records.append(record)

    # 未被官网索引匹配的全文表记录也保留，避免官网索引缺项造成数据丢失。
    for full_row in full:
        if id(full_row) not in used_full:
            records.append(dict(full_row))

    # 知网记录按标题精确匹配补充；无法唯一匹配的记录单独保留。
    by_key = defaultdict(list)
    for record in records:
        by_key[norm_text(record["title"])].append(record)

    for cnki_row in cnki:
        key = norm_text(cnki_row["title"])
        matches = by_key.get(key, [])

        if len(matches) == 1:
            record = matches[0]

            if cnki_row.get("authors_raw") and not record.get("authors_raw"):
                record["authors_raw"] = cnki_row["authors_raw"]

            if cnki_row.get("journal") and not record.get("journal"):
                record["journal"] = cnki_row["journal"]

            if cnki_row.get("publish_date") and not record.get("publish_date"):
                record["publish_date"] = cnki_row["publish_date"]

            current_sources = record.get("source", "")
            if "知网学院检索" not in current_sources.split("+"):
                record["source"] = current_sources + "+知网学院检索"
        else:
            records.append(dict(cnki_row))

    # 以规范化标题 + 可识别年份生成稳定键；重复标题的来源信息合并。
    grouped = {}
    duplicate_count = 0

    for record in records:
        title = (record.get("title") or "").strip()
        if not title:
            continue

        date_text = record.get("publish_date") or record.get("journal") or ""
        year_match = re.search(r"(?:19|20)\d{2}", date_text)
        year = year_match.group(0) if year_match else ""
        key_base = norm_text(title) + "|" + year

        if key_base in grouped:
            duplicate_count += 1
            old_record = grouped[key_base]

            for field, value in record.items():
                if value and not old_record.get(field):
                    old_record[field] = value

            sources = set(
                filter(None, (old_record.get("source") or "").split("+"))
            )
            sources.update(
                filter(None, (record.get("source") or "").split("+"))
            )
            old_record["source"] = "+".join(sorted(sources))
        else:
            grouped[key_base] = dict(record)

    output = []

    for key_base, record in grouped.items():
        year_match = re.search(
            r"(?:19|20)\d{2}",
            (record.get("publish_date") or "")
            + " "
            + (record.get("journal") or ""),
        )
        publish_year = year_match.group(0) if year_match else ""
        source_key = hashlib.sha256(key_base.encode("utf-8")).hexdigest()

        output.append(
            {
                "source_key": source_key,
                "title": record.get("title", ""),
                "authors_raw": record.get("authors_raw", ""),
                "journal": record.get("journal", ""),
                "publish_date": record.get("publish_date", ""),
                "publish_year": publish_year,
                "abstract": record.get("abstract", ""),
                "keywords": record.get("keywords", ""),
                "funding": record.get("funding", ""),
                "doi": record.get("doi", ""),
                "cnki_url": record.get("cnki_url", ""),
                "official_url": record.get("official_url", ""),
                "source_flags": record.get("source", ""),
                "source_line": record.get("source_line", ""),
            }
        )

    output.sort(
        key=lambda row: (row["publish_year"], row["title"]),
        reverse=True,
    )
    return output, duplicate_count


def build_education(path):
    """读取 teachers.json，保留本科、硕士、博士及其他经历原始信息。"""
    content, encoding = read_text_with_fallback(path)

    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"教师教育背景 JSON 格式错误：{path}\n"
            f"行：{exc.lineno}，列：{exc.colno}\n"
            f"原因：{exc.msg}"
        ) from exc

    teachers = data.get("teachers", []) if isinstance(data, dict) else data
    if not isinstance(teachers, list):
        raise ValueError(
            f"teachers.json 的 teachers 字段应为数组，当前类型：{type(teachers).__name__}"
        )

    rows = []

    for teacher in teachers:
        if not isinstance(teacher, dict):
            continue

        name = (teacher.get("name") or "").strip()
        if not name:
            continue

        for key, stage in (
            ("undergraduate", "本科"),
            ("graduate", "硕士"),
            ("doctorate", "博士"),
        ):
            item = teacher.get(key)
            if not item:
                continue

            if not isinstance(item, dict):
                # 原始资料若不是对象，仍保留文本，不自行推断学校字段。
                institution_name = str(item).strip()
                longitude = ""
                latitude = ""
            else:
                institution_name = (item.get("name") or "").strip()
                longitude = (
                    item.get("longitude")
                    if item.get("longitude") is not None
                    else ""
                )
                latitude = (
                    item.get("latitude")
                    if item.get("latitude") is not None
                    else ""
                )

            if institution_name:
                rows.append(
                    {
                        "teacher_name_raw": name,
                        "degree_stage": stage,
                        "institution_name": institution_name,
                        "longitude": longitude,
                        "latitude": latitude,
                        "source_file": "data/teachers.json",
                        "source_note": "",
                    }
                )

        other = (teacher.get("other institutions") or "").strip()
        if other:
            rows.append(
                {
                    "teacher_name_raw": name,
                    "degree_stage": "其他经历",
                    "institution_name": other,
                    "longitude": "",
                    "latitude": "",
                    "source_file": "data/teachers.json",
                    "source_note": "原始字段为 other institutions，未推断学历层次",
                }
            )

    print(f"[读取] 教师教育背景：{len(rows)} 条，编码：{encoding}")
    return rows


def write_csv(path, rows, fieldnames):
    """统一以 UTF-8-SIG 输出，便于 Windows Excel 正确识别中文。"""
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8-sig", newline="") as file_obj:
        writer = csv.DictWriter(
            file_obj,
            fieldnames=fieldnames,
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    official_path = DATA / "Guanwang_papers.csv"
    full_path = DATA / "Guanwang_papers_full_sum.csv"
    cnki_path = DATA / "CNKI_山东大学 政治与公共管理学院.csv"
    teachers_path = DATA / "teachers.json"

    input_paths = (
        official_path,
        full_path,
        cnki_path,
        teachers_path,
    )

    missing_files = [path for path in input_paths if not path.exists()]
    if missing_files:
        missing_text = "\n".join(str(path) for path in missing_files)
        raise SystemExit(f"缺少以下原始文件：\n{missing_text}")

    official = read_official_index(official_path)
    full = read_full_papers(full_path)
    cnki = read_cnki(cnki_path)

    papers, duplicate_count = merge_papers(official, full, cnki)
    education = build_education(teachers_path)

    write_csv(
        OUT / "research_papers_staging.csv",
        papers,
        [
            "source_key",
            "title",
            "authors_raw",
            "journal",
            "publish_date",
            "publish_year",
            "abstract",
            "keywords",
            "funding",
            "doi",
            "cnki_url",
            "official_url",
            "source_flags",
            "source_line",
        ],
    )

    write_csv(
        OUT / "teacher_education_staging.csv",
        education,
        [
            "teacher_name_raw",
            "degree_stage",
            "institution_name",
            "longitude",
            "latitude",
            "source_file",
            "source_note",
        ],
    )

    report = {
        "official_index_rows": len(official),
        "full_paper_rows": len(full),
        "cnki_rows": len(cnki),
        "paper_staging_rows": len(papers),
        "paper_duplicate_merge_events": duplicate_count,
        "paper_rows_with_abstract": sum(
            bool(row["abstract"]) for row in papers
        ),
        "paper_rows_with_doi": sum(bool(row["doi"]) for row in papers),
        "paper_rows_with_authors": sum(
            bool(row["authors_raw"]) for row in papers
        ),
        "education_rows": len(education),
        "education_teachers": len(
            {row["teacher_name_raw"] for row in education}
        ),
        "education_by_stage": {
            stage: sum(row["degree_stage"] == stage for row in education)
            for stage in ("本科", "硕士", "博士", "其他经历")
        },
        "warnings": [
            "本脚本只生成 staging CSV，不写数据库。",
            "官网索引链接为原始相对路径，未擅自补造域名。",
            "教师姓名匹配在 Django 导入阶段按数据库 User.real_name 动态执行。",
            "作者无法唯一匹配时只保留 authors_raw，不自动创建教师或作者关系。",
            "同名论文按规范化标题和可识别年份合并；合并结果需抽样复核。",
            "原始文件读取时依次尝试 UTF-8、GB18030、GBK 和 UTF-16 等编码。",
        ],
    }

    report_path = OUT / "research_import_qa_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\n数据整理完成。")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\n输出目录：{OUT}")
    print("注意：以上仅为数据预处理结果，尚未写入数据库。")


if __name__ == "__main__":
    main()
