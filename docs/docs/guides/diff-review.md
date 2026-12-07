# Explaining a Diff or Merge Request

`cdr explain-diff` reads a commit, a branch range or your uncommitted work and explains it with the code graph. It reports what changed at the symbol level, who calls the changed code from outside the diff, what may break, and an order to read the change in. It uses no LLM: every line of the report comes from git and the graph.

![Scrolling through a diff explanation: headline numbers, a treemap of every indexed file with changed files in amber and their callers in violet, the callers of each changed symbol, the reading order and the independent changes](../images/cgc-explain-diff-demo.gif)

---

## 1. Choose What to Explain

```bash
cdr explain-diff                      # uncommitted work against HEAD
cdr explain-diff HEAD                 # the last commit against its parent
cdr explain-diff main..feature        # everything on feature since it left main
cdr explain-diff main...feature       # same: both forms use the merge base
cdr explain-diff a1b2c3d              # one commit
```

A revision must look like a git revision (letters, digits and `_ . / ~ ^ @ { } -`, not starting with `-`). Anything else is refused before git runs.

Index the repository first (`cdr index .`) so the report can list callers. Without an index, or with `--no-graph`, you still get the symbol-level changes, and the report says that impact was not checked.

---

## 2. Pick an Output

| Format | Command | Use it for |
| :--- | :--- | :--- |
| Text | `cdr explain-diff HEAD` | A quick look in the terminal. |
| Markdown | `cdr explain-diff main..HEAD -f markdown` | Pasting into a pull request or merge request description. |
| JSON | `cdr explain-diff HEAD -f json` | Scripts and CI. The shape is versioned by `contract_version`. |
| HTML | `cdr explain-diff HEAD -f html -o review.html` | A self-contained page with the blast-radius treemap and caller diagrams. Without `-o` it writes `cdr-diff.html`. |

Other options:

| Option | Meaning |
| :--- | :--- |
| `--repo`, `-r` | Repository to read (default: the current directory's git root). |
| `--depth`, `-d` | How far up the call chain to follow callers, 1 to 5 (default 2). |
| `--no-graph` | Skip the graph: symbol changes only. |
| `--context`, `-c` | Use a named context's database. |

---

## 3. Read the Report

![A diff explanation: five headline numbers, then every indexed file as a treemap with the changed files lit amber and the files that call them marked violet](../images/cgc-explain-diff.png)

- **Headline numbers.** Files and symbols changed, contracts changed (removed, renamed or re-signatured symbols), production callers outside the diff, and how many independent changes the diff contains.
- **Symbol changes.** Each changed line is mapped to its function or class and classified as *added*, *removed*, *renamed*, *signature changed* or *body changed*. A signature change is judged for its callers:
    - **breaking**: a parameter was removed, renamed or reordered, or a new parameter has no default;
    - **compatible**: only new parameters with defaults were added.
- **Who calls what changed.** Production and test callers outside the diff are listed separately, with a bounded walk further up the chain (`--depth`).

    ![Changed symbols on the right, each joined to the functions outside the diff that call it](../images/cgc-explain-diff-callers.png)

- **May break.** Removed or incompatible symbols that still have production callers outside the diff.
- **Independent changes.** When nothing in the graph links two groups of changed files, the diff is reported as separate changes that could be reviewed or merged on their own. Tests and non-code files are listed beside the groups.
- **Suggested reading order.** Callees before callers, one group at a time, so each change is read after the code it relies on.
- **Review these files first.** In a diff of more than one file, each changed file gets a review priority from 0 to 10 with the reasons behind it: callers it may break, callers outside the diff, the complexity of the code touched, how often the file changed in recent history, and partners missing from the diff. It is a ranking aid for big merge requests, not a defect prediction.
- **Usually changes with these, but not in this diff.** From the last 500 commits: a file that changed together with a changed file in at least 3 commits and at least 60% of that file's commits, still exists, and is not in this diff. Formatting sweeps (commits touching more than 30 files) are ignored. This catches the schema, client, migration or fixture update that was forgotten.
- **Tests to run.** Test files the diff changes, tests the graph shows calling a changed symbol, and tests named after a changed file in the same language (`test_cart.py`, `cart_test.go`, `cart.test.ts`, `CartTest.java` for `cart`), each with its reason. When they are all Python files a ready `pytest` line is printed. Changed source files that no test reaches are named, so a missing test is visible.
- **What was not checked.** A part that could not run (no index, a file that failed to parse) says so instead of looking empty.

---

## 4. Use It from an AI Assistant

The same explanation is the `explain_diff` MCP tool:

| Argument | Meaning |
| :--- | :--- |
| `revspec` | Revision or range, as above. Omit for uncommitted work. |
| `repo_path` | Repository path. |
| `depth` | 1 to 5, default 2. |
| `format` | `json` (default) or `markdown`. |

The JSON answer carries `review_priority`, `tests` (with `command` and `untested`) and `co_change` beside the symbol, caller and grouping fields.

The review priority, co-change and test selection ideas come from [repowise](https://github.com/repowise-dev/repowise)'s change review; this version computes them from git and the graph alone, with no extra index.

An invalid revision returns an `invalid_arguments` error instead of running git.

---

## 5. Limits

- Callers come from the graph's `CALLS` edges. Name-based call resolution can attach a caller to the wrong function of the same name, so check surprising callers against the source.
- Explaining a diff against an index built at a different commit can miss callers that were added since. Symbol classification is not affected: it parses both sides of the diff directly.
- Markup files (HTML, CSS, Markdown and similar) are listed but not parsed into symbols.
