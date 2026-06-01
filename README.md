# 3n Skills

这个仓库用于集中管理我的 Codex skills。

当前采用一个仓库管理多个 skill 的方式。每个一级子目录代表一个独立 skill，目录内必须包含 `SKILL.md`。

## 当前包含的 skill

| Skill | 说明 |
| --- | --- |
| `project-doc-maintainer` | 维护项目开发过程中的 `docs/` 文档体系，包括临时文档、功能文档、方案文档、审查文档、经验文档和文档索引规则。 |

## 目录结构

```text
3n-skills/
  project-doc-maintainer/
    SKILL.md
    evals/
    references/
    scripts/
```

`project-doc-maintainer/scripts/audit_docs.py` 是可选的只读校验脚本，只使用 Python 标准库，可在 Windows 和 macOS 上运行。脚本不会改写项目文件。

## 使用方式

在需要使用这些 skill 的设备上，将目标 skill 目录同步到 Codex 的 skills 目录：

```text
C:\Users\<用户名>\.codex\skills\
```

例如：

```text
C:\Users\<用户名>\.codex\skills\project-doc-maintainer\SKILL.md
```

如果直接克隆整个仓库，可以只复制或同步需要的子目录到 `.codex\skills`。

## 维护方式

日常迭代在本仓库中进行：

```powershell
git pull
git add .
git commit -m "更新 skill"
git push
```

新增 skill 时，在仓库根目录创建新的一级子目录，并在其中放置 `SKILL.md`：

```text
3n-skills/
  new-skill-name/
    SKILL.md
```

## 注意事项

- 不要提交账号、token、私有配置或包含敏感信息的内容。
- `SKILL.md` 是 skill 的核心入口，目录名就是 skill 的安装目录名。
- 不同软件未必原生支持 Codex skill 格式；对于其他软件，可以把 `SKILL.md` 作为规则文档或提示词来源进行适配。
