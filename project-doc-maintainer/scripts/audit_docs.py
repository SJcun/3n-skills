#!/usr/bin/env python3
"""只读检查项目 docs 文档体系，不修改任何文件。"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote


CATEGORY_NAMES = ("临时", "功能", "方案", "审查", "经验")
EXECUTION_TYPES = {"方案", "方案实现", "审查", "审查修复"}
NO_EXECUTION_TYPES = {"功能", "经验"}
VALID_EXECUTION_STATES = {"未开始", "进行中", "已完成"}
FILENAME_PATTERN = re.compile(r"^(?P<number>\d{3})_(?P<title>.+)\.md$")
ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*]')
METADATA_PATTERN = re.compile(r"^-\s*(?P<key>[^：:]+)[：:]\s*(?P<value>.*)$")
LINK_PATTERN = re.compile(r"!?\[[^\]]*]\((?P<target>[^)]+)\)")
PENDING_DRAFT_HEADING = re.compile(r"^##\s+待确认草稿\s*$", re.MULTILINE)
TITLE_SUFFIXES = ("方案实现", "审查修复", "经验总结", "能力说明", "功能说明", "方案", "审查")


@dataclass(frozen=True)
class Document:
    """保存单篇文档的路径、命名和元信息。"""

    path: Path
    category: str
    number: str
    title: str
    doc_type: str | None
    execution_state: str | None
    text: str


@dataclass(frozen=True)
class Issue:
    """保存一条审计结果，便于统一排序和输出。"""

    level: str
    message: str


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""

    parser = argparse.ArgumentParser(description="只读检查项目 docs 文档体系")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
        help="项目根目录，默认使用当前工作目录",
    )
    return parser.parse_args()


def read_text(path: Path) -> str:
    """读取 UTF-8 Markdown 文档，并兼容带 BOM 的文件。"""

    return path.read_text(encoding="utf-8-sig", errors="replace")


def parse_metadata(text: str) -> dict[str, str]:
    """提取 Markdown 顶部列表形式的元信息。"""

    metadata: dict[str, str] = {}
    for line in text.splitlines():
        match = METADATA_PATTERN.match(line.strip())
        if match:
            metadata[match.group("key").strip()] = match.group("value").strip()
    return metadata


def collect_documents(docs_root: Path, issues: list[Issue]) -> list[Document]:
    """扫描分类目录，构建文档清单并报告命名问题。"""

    documents: list[Document] = []
    for category in CATEGORY_NAMES:
        category_dir = docs_root / category
        if not category_dir.is_dir():
            issues.append(Issue("WARN", f"缺少分类目录：{category_dir}"))
            continue

        for path in sorted(category_dir.rglob("*.md")):
            match = FILENAME_PATTERN.match(path.name)
            if not match:
                issues.append(Issue("WARN", f"文件名不符合 NNN_中文标题.md：{path}"))
                continue

            text = read_text(path)
            metadata = parse_metadata(text)
            documents.append(
                Document(
                    path=path,
                    category=category,
                    number=match.group("number"),
                    title=match.group("title"),
                    doc_type=metadata.get("类型"),
                    execution_state=metadata.get("执行状态"),
                    text=text,
                )
            )
    return documents


def check_document_metadata(documents: list[Document], issues: list[Issue]) -> None:
    """检查文件名、编号、类型和执行状态是否符合规则。"""

    for document in documents:
        if ILLEGAL_FILENAME_CHARS.search(document.path.name):
            issues.append(Issue("ERROR", f"文件名包含 Windows 非法字符：{document.path}"))

        metadata = parse_metadata(document.text)
        if metadata.get("编号") != document.number:
            issues.append(
                Issue(
                    "ERROR",
                    f"文件名编号与正文元信息不一致：{document.path} "
                    f"(文件名 {document.number}，正文 {metadata.get('编号', '缺失')})",
                )
            )

        if not document.doc_type:
            issues.append(Issue("WARN", f"正文缺少类型元信息：{document.path}"))
            continue

        if document.doc_type in EXECUTION_TYPES:
            if document.execution_state not in VALID_EXECUTION_STATES:
                issues.append(
                    Issue(
                        "ERROR",
                        f"执行状态缺失或非法：{document.path} "
                        f"({document.execution_state or '缺失'})",
                    )
                )
        elif document.doc_type in NO_EXECUTION_TYPES and document.execution_state:
            issues.append(Issue("WARN", f"功能或经验文档不应包含执行状态：{document.path}"))


def normalize_topic(title: str) -> str:
    """移除常见文档类型后缀，用于辅助识别编号冲突。"""

    normalized = title
    for suffix in TITLE_SUFFIXES:
        if normalized.endswith(suffix):
            normalized = normalized[: -len(suffix)]
            break
    return normalized


def check_numbering(documents: list[Document], issues: list[Issue]) -> None:
    """报告下一个编号，并提示可能属于不同主题的同编号文档。"""

    if not documents:
        issues.append(Issue("INFO", "当前没有可编号文档，下一个可用编号：001"))
        return

    numbers = sorted({int(document.number) for document in documents})
    issues.append(Issue("INFO", f"下一个可用编号：{max(numbers) + 1:03d}"))

    by_number: dict[str, list[Document]] = {}
    for document in documents:
        by_number.setdefault(document.number, []).append(document)

    # 同编号允许关联文档共存；这里只报告标题主题明显不同的情况，留给人工确认。
    for number, same_number_docs in sorted(by_number.items()):
        topics = {normalize_topic(document.title) for document in same_number_docs}
        if len(topics) > 1:
            paths = "；".join(str(document.path) for document in same_number_docs)
            issues.append(Issue("WARN", f"同编号文档可能属于不同主题，请确认编号 {number}：{paths}"))


def clean_link_target(raw_target: str) -> str | None:
    """清理 Markdown 链接目标，忽略外部链接和页内锚点。"""

    target = raw_target.strip().strip("<>")
    if not target or target.startswith("#"):
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", target) or target.startswith("mailto:"):
        return None
    return unquote(target.split("#", 1)[0].split("?", 1)[0])


def collect_linked_paths(markdown_path: Path) -> set[Path]:
    """解析单篇 Markdown 中的本地链接，并转换为绝对路径。"""

    linked_paths: set[Path] = set()
    for match in LINK_PATTERN.finditer(read_text(markdown_path)):
        target = clean_link_target(match.group("target"))
        if target:
            linked_paths.add((markdown_path.parent / target).resolve())
    return linked_paths


def check_broken_links(docs_root: Path, issues: list[Issue]) -> None:
    """检查 docs 目录中 Markdown 文件引用的本地路径是否存在。"""

    for markdown_path in sorted(docs_root.rglob("*.md")):
        for linked_path in sorted(collect_linked_paths(markdown_path)):
            if not linked_path.exists():
                issues.append(Issue("ERROR", f"相对链接指向不存在的路径：{markdown_path} -> {linked_path}"))


def check_index(docs_root: Path, documents: list[Document], issues: list[Issue]) -> None:
    """检查 docs/README.md 是否覆盖正式文档和待确认草稿。"""

    index_path = docs_root / "README.md"
    if not index_path.is_file():
        issues.append(Issue("ERROR", f"缺少文档总索引：{index_path}"))
        return

    index_text = read_text(index_path)
    linked_paths = collect_linked_paths(index_path)
    if not PENDING_DRAFT_HEADING.search(index_text):
        issues.append(Issue("WARN", f"文档总索引缺少“待确认草稿”区域：{index_path}"))

    for document in documents:
        if document.path.resolve() in linked_paths:
            continue
        if document.category == "临时":
            issues.append(Issue("WARN", f"待确认草稿未在 docs/README.md 中列出：{document.path}"))
        else:
            issues.append(Issue("WARN", f"正式文档未在 docs/README.md 中列出：{document.path}"))


def print_report(project_root: Path, issues: list[Issue]) -> None:
    """按严重程度输出审计报告。"""

    print(f"项目根目录：{project_root}")
    print("审计模式：只读，不会修改任何文件")
    print()

    if not issues:
        print("[OK] 未发现问题")
        return

    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    for issue in sorted(issues, key=lambda item: (order[item.level], item.message)):
        print(f"[{issue.level}] {issue.message}")


def main() -> int:
    """执行完整审计流程并返回适合脚本调用的退出码。"""

    args = parse_args()
    project_root = args.project_root.resolve()
    docs_root = project_root / "docs"
    issues: list[Issue] = []

    if not docs_root.is_dir():
        issues.append(Issue("ERROR", f"缺少 docs 目录：{docs_root}"))
        print_report(project_root, issues)
        return 1

    documents = collect_documents(docs_root, issues)
    check_document_metadata(documents, issues)
    check_numbering(documents, issues)
    check_broken_links(docs_root, issues)
    check_index(docs_root, documents, issues)
    print_report(project_root, issues)
    return 1 if any(issue.level == "ERROR" for issue in issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())
