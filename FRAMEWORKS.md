# Included frameworks (vendored at pinned commits)

The three frameworks are included as plain copies of their source tree at the commits analysed in the paper
(Section 3.3; `Algorithms/2026-12-02_analysis/00_basis/repos/repos_pinned.csv`). Framework code is not edited;
our own code lives outside the `framework/` folders. Licences of the frameworks are kept in each `framework/LICENSE`.

| Folder | Repository | Commit | Licence | Files (expected) |
|---|---|---|---|---|
| `edsl/framework/` | https://github.com/expectedparrot/edsl | `6ab7077cdf75e0b76c9ca020c3a77b3627e9e448` (2026-11-29, v1.0.8.dev1) | MIT | 2108 (+13 symlinks, see below) |
| `sotopia/framework/` | https://github.com/sotopia-lab/sotopia | `a0aaafb440e570e5e61b7c44a44e5e417c545383` (2026-01-06, v0.1.5) | see `framework/LICENSE` | 307 |
| `concordia/framework/` | https://github.com/google-deepmind/concordia | `b79e63bdde0cce2bc67430a54f25822217abd5ce` (2026-11-27, v2.4.0) | Apache-2.0 | 1396 |

## How they were imported (11.12.2026)
1. `git archive --format=tar --prefix=framework/ <commit>` from the local clones in
   `Algorithms/2026-12-02_analysis/00_basis/repos/` (read only; HEAD of each clone checked = pinned commit).
   Archives in `_import/` (not committed): sha256 prefixes `edsl 05f03f77063dc328`, `sotopia e561572ee94fd060`,
   `concordia 7b5209eaf8d4b31b`. File counts in the archives match `repos_pinned.csv` (EDSL 2108 files + 13 symlinks = 2121).
2. Unpacked by `setup/01_setup.ps1` with Windows `tar`.
3. Not unpacked: 13 symlinked images in `edsl/framework/docs/images/en/latest/` (Windows cannot create them without
   developer mode; documentation only).
4. Present on disk but excluded from git: `edsl/framework/docs/notebooks/nightmare_before_christmas_survey.ipynb`
   (89 MB documentation notebook, close to GitHub's 100 MB file limit; not needed).
5. EDSL's own `.gitignore` (inside `edsl/framework/`) would hide 114 files that are part of the pinned commit
   (package templates, macro examples, test data). They are added to git explicitly with
   `git add -f --pathspec-from-file=setup/git_force_add.txt`, so the repository holds the complete tree.
6. The clones were made with `GIT_LFS_SKIP_SMUDGE=1`; files stored in Git LFS (if any) are pointer files here as well.
