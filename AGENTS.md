# AGENTS.md

Guidance for coding agents, and the people driving them, working on this repository.

## What this repo is

TextTest is an application-independent tool for text-based functional ("approval") testing. It runs a target program with defined inputs and compares the output files it produces against stored "gold standard" files. It is both a standalone tool and a Python framework that users plug their own configurations, comparators and reporters into.

TextTest also tests itself. The self-tests live in a separate repo, [texttest/selftest](https://github.com/texttest/selftest), and TextTest itself runs them. CI checks them out to `tests/selftest`. So when you work here, you are usually editing the framework that runs its own tests, not test code.

The Windows installer ships TextTest together with the Meld diff tool. That is what `setup_win32.py` and `meld_build_helpers.patch` are for. Meld is **not** part of this codebase: the Windows build workflow fetches it from GitHub (see "Windows installer build" below).

## `texttest` and `texttestc`

Both names run the same code (`texttestlib:main`). They differ only in how Windows launches them:
- On Linux and macOS they are identical.
- In a pip install on Windows they are also identical: both are console programs.
- In the Windows installer (MSI) build, `texttest.exe` is a GUI program with no console, so anything it prints is lost. `texttestc.exe` is the console version of the same program. The installer adds itself to `PATH`, so on a machine that has it, a bare `texttest` or `texttestc` may run the installed copy instead of your checkout. Call the executable in your venv by its path.

The executable's name does not choose the interface. Options do:
- `-gx`: static GUI
- `-g`: dynamic GUI
- `-con`: console interface (legacy, not actively developed)
- `-b <session>`: batch mode, which is headless and writes reports

With none of these, the `default_interface` config entry decides. Its default is the static GUI, from which you start test runs in the dynamic GUI. Use `-b` to run headless.

## Development install

```
pip install -e .
```

## Self-tests

There is no separate lint or unit-test command: the self-test suite is the only check of correctness. CI (`.github/workflows/self-test.yml`) runs the whole suite on every push and pull request, so you don't have to run all of it yourself. Running the tests near your change locally is much quicker than waiting for CI, though.

### Setup: the checkout must be a virtual environment

**The checkout that the self-tests run against (`-c`, `TEXTTEST_CHECKOUT`) must be a virtual environment with TextTest and CaptureMock installed in it. It must not be this source tree.**
- **What the self-tests expect:** they find the TextTest under test by venv layout:
  - `$TEXTTEST_CHECKOUT/bin/texttest` (`Scripts/texttest.exe` on Windows)
  - `bin/python` (`Scripts/python.exe`)
  - `bin/interpretcore`
  
  On Linux and macOS they also put `$TEXTTEST_CHECKOUT/bin` on `PATH`.
- **What goes wrong with the source tree:** point `-c` at the source tree and its `bin/texttest` script still runs, but under whatever Python is on `PATH`, usually without CaptureMock. Many tests then fail for reasons that have nothing to do with your change.

Create the venv like this. It mirrors CI, except that CI installs CaptureMock from its GitHub master rather than PyPI:
```
git clone https://github.com/texttest/selftest tests/selftest
python -m venv venv
venv/bin/pip install capturemock -e .        # Linux / macOS
venv\Scripts\pip install capturemock -e .    # Windows
```

Install TextTest editable (`-e .`, from this repo), so that your code changes take effect in the venv without reinstalling. If you are also changing CaptureMock, clone [texttest/capturemock](https://github.com/texttest/capturemock) and install that editable as well (`pip install -e <capturemock-clone>`) instead of from PyPI.

### Running the whole suite, as CI does

```
# Linux (on macOS use -v darwin.ci)
TEXTTEST_HOME=$PWD/tests venv/bin/texttest -c $PWD/venv -b ci -v ci
# Windows (PowerShell)
$env:TEXTTEST_HOME = "$pwd\tests"; venv\Scripts\texttestc.exe -c $PWD\venv -b ci -v ci
```

### Running one test or a subset

```
<venv>/bin/texttest -c <venv> -d <selftest-checkout> -a texttest -b local -t EditFilePreserveModTime -l
```
(On Windows, use `<venv>\Scripts\texttestc.exe`.)
- `-c <venv>`: the TextTest under test. This must be the venv described above, not the source tree.
- `-d <dir>`: where to find the tests (the selftest checkout). An alternative to setting `TEXTTEST_HOME`.
- `-a texttest`: the application, matching the selftest repo's `config.texttest`.
- `-b local`: batch session "local". Runs headless and prints the results.
- `-t <text>`: tests whose name contains the text.
- `-ts <text>`: tests whose full path, e.g. `TestSelf/TestData/Console`, contains the text. Both `-t` and `-ts` take regular expressions that can match anywhere. `-ts Console`, for example, selects every test with `Console` anywhere in its path (`TestSelf/TestSelection/Console`, `QueueSystems/.../Console` and so on), so qualify it with path elements.
- `-l`: run the tests directly instead of through the queue system, and stream the results inline. Handy for one test, but much slower over many: leave it out when you run a large subset you expect to pass.

The executable you start is only the outer test runner. The TextTest under test is always the one in the `-c` venv. Run the venv's own executable too, as CI does, so that the runner understands any new config entries the self-tests use. A TextTest installed elsewhere and found on `PATH` may be too old for them.

The option definitions live in `addToOptionGroups` in `texttestlib/default/__init__.py` and `texttestlib/queuesystem/__init__.py`. Don't invent flags or test-suite layout from memory.

### Debugging a failing self-test

- **Where results go:** `~/.texttest/tmp/<app>[.<version>].<timestamp>.<pid>/` (for the self-tests, e.g. `texttest.20Nov100813.38940`), or under `$TEXTTEST_TMP` if it is set. Batch runs delete earlier run directories unless you pass `-keeptmp`, so normally only the latest run's directory is there.
- **What each test directory holds:** `framework_tmp/<stem>.texttestcmp` is the output the test produced, after filtering. It is compared against the stored `<stem>.texttest` in the selftest checkout. When filtering changes that stored file, the filtered copy sits beside it as `<stem>.texttestorigcmp`.
- **Keeping the inner run's files:** the inner TextTest run writes to `texttesttmp/` inside the test's sandbox, which is normally gone afterwards. To keep it, add `-keeptmp` to the test's `options.texttest`, creating the file if there is none. That file is the inner TextTest's command line, so the inner run then keeps its sandbox, its produced files and its own `framework_tmp/`. Remove the flag again before committing.

### What the self-tests don't cover

The GUI self-tests (the `GUI/` directories) are disabled. So are the version-control tests, because they need the GUI. Their extra versions (`gui`, `cvs`, `bzr`, `hg`, `git`) are commented out in the selftest repo's `config.texttest`. They are driven by StoryText, which was written for the old PyGTK UI and has not been ported to PyGObject.

So changes under `texttestlib/default/gtkgui/`, including `version_control/`, have no automated coverage. The disabled tests' usecase files (`usecase.texttest` and similar) and stored gold standards still describe the intended GUI behaviour: read them when you change GUI code. Check GUI changes by hand, and say in the PR how you checked them.

## Changes that need self-test changes too

Many changes here also need changes in the selftest repo: new tests, or updated gold standards. Adding or changing a config entry, for example, changes the configuration help stored in `TestSelf/Documentation/ConfigFileEntriesPosix`. Make such changes as a pair of PRs:
- **Use the same branch name in both repos.** CI looks for a selftest branch with this branch's name, first in the PR author's own selftest fork, then in `texttest/selftest`. If it finds none, it uses selftest `master`, and the PR here will usually fail.
- **Push the selftest branch first, or at the same time.** A CI run that starts before that branch exists uses selftest `master`. Once the branch exists, push again or re-run the failed jobs.
- **Keep the selftest branch mergeable with selftest `master`.** For a PR run, CI merges selftest `master` into your selftest branch, just as GitHub tests this PR merged into `master`. If that merge conflicts, the run fails: merge selftest `master` into your branch.
- **Link each PR to the other.**
- **Merge the selftest PR first, then the one here.** The CI run on `master` after the merge then finds the updated self-tests on selftest `master`.

The selftest repo has no CI of its own: its PRs are tested only through the paired PR here.

## Version, Python and GTK requirements

`texttestlib/texttest_version.py` is the single source of truth for the version, which `pyproject.toml` reads via `tool.setuptools.dynamic`. It also sets `required_python_version` (3.9) and `required_pygtk_version` (3.18).

The CI matrix covers Python 3.9–3.15:
- Windows: every version, plus an MSYS2 build.
- Linux: 3.10 and later.
- macOS: 3.11 and later.

So 3.9 is tested only on Windows. Keep the code 3.9-compatible all the same.

## Architecture

**Entry point.** `texttestlib/__init__.py` → `main()` → `engine.TextTest().run()`. The `bin/texttest` script and the `texttest` and `texttestc` console scripts in `pyproject.toml` all call `texttestlib.main`.

The framework is organised around a few orthogonal concepts.

**Config classes (the plug-in points).** A config file (`config.<appname>` in the test suite directory) names a Python module that supplies `getConfig(optionMap)`. The default chain:
- `texttestlib/default/__init__.py` holds `Config`, the default configuration. It is built from sub-modules:
  - `sandbox`: test sandbox directories
  - `comparetest`, `comparefile` and `rundependent`: collecting and comparing files
  - `runtest`: runs the program under test
  - `performance`, `batch/` and `console`
- `texttestlib/queuesystem/__init__.py` holds `QueueSystemConfig`, derived from `default.Config`. It adds support for spreading test runs over a grid or cloud.
  - The backends are sibling files, built on `abstractqueuesystem.py` and `gridqueuesystem.py`: `sge.py`, `lsf.py`, `condor.py`, `nomad.py` (with `nomadapi.py`), `ec2cloud.py` and `local.py`.
  - The master/slave split is in `masterprocess.py` and `slavejobs.py`.

User projects then derive their own Config from one of these.

**Test model (`texttestlib/testmodel.py`).** `Application` is the root object, built from a `config.<appname>` file. It owns a tree of `TestSuite` and `TestCase` nodes. `DirectoryCache` is the filesystem-aware lookup used everywhere to find versioned files (`environment.<version>`, `options.<version>` and so on).

**Plugins, Observable and Responder (`texttestlib/plugins.py`).** These are cross-cutting base classes. Most components in the engine are `Responder`s, which receive notifications, and/or `Observable`s, which emit them.
- At startup, `engine.py` registers responders: `UniqueNameFinder`, `Activator`, `testmodel.AllCompleteResponder`, the GUI controller, the action runner and so on.
- Suites then broadcast `Add`, `StartRead`, `AllRead` and `AllReadAndNotified` events.
- A new cross-cutting feature is typically a new responder.

**GUIs (`texttestlib/default/gtkgui/`).** Built on GTK 3 via PyGObject. Two GUIs share one process: the static GUI (`default_gui-static.xml`), for creating and managing tests, and the dynamic GUI (`default_gui-dynamic.xml`), for running tests and examining failures.
- UI definitions are XML files in `texttestlib/etc/`. The Python side is under `default/gtkgui/`.
- `default_gui/` holds the GUI actions: admin, running, file viewing, selection and so on.
- `version_control/` holds the version-control integrations: `cvs.py`, `bzr.py`, `hg.py` and `git.py`, built on `vcs_independent.py`.

**Bug-tracker integrations** are in `texttestlib/default/knownbugs/`: `bugzilla.py`, `bugzillav2.py`, `trac.py`, `github.py`, `jira.py` and `azdevops.py`. A user's config selects one by name.

**Batch runs and reporting (`texttestlib/default/batch/`).** HTML report generation (`testoverview.py`, `summarypages.py`, `externalreport.py`, `ci.py` and others). It also contains the bundled HTMLgen library (`HTMLgen.py`, `HTMLcolors.py`, `imgsize.py`), which is vendored, not a modern dependency: don't modernise or reformat it.

**Other top-level pieces.**
- `interpretcore/` is a small standalone tool, with its own console script `interpretcore`, for interpreting Unix core files.
- `libexec/`, `images/`, `log/` and `etc/` ship as package data.
- `logconfiggen.py` generates logging configs.

## Windows installer build

`.github/workflows/msys2-build.yml` does the following:
1. Clones Meld (`GNOME/meld`).
2. Applies `meld_build_helpers.patch` to it.
3. Copies `bin/`, `texttestlib/` and `setup_win32.py` into the Meld checkout.
4. Runs `python3 setup_win32.py bdist_dumb bdist_msi` under MSYS2.

`setup_win32.py` imports `meld.build_helpers`, so it only works inside that patched Meld checkout. Don't try to run it anywhere else. The patch likewise applies only to that Meld checkout, not to anything in this repo.

## Things that often trip people up

- `wininstall/` holds the installer icon, which the MSYS2 build uses, and an NSIS script. `build/`, `dist/` and `TextTest.egg-info/` are git-ignored build output.
- The documentation is split between the legacy site, https://texttest.sourceforge.net, and a new site under construction, https://www.texttest.org. Don't make up URLs: use the ones in `pyproject.toml` and `readme.txt`.
- Keep diffs focused on the change. Don't reformat unrelated code or add dependencies without discussing it first.
