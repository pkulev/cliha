# Changelog

Each release has a section headed `## <version> (<YYYY-MM-DD>)`. It becomes the
notes of the GitHub release; `poe release-notes` prints it for the current
version and fails when it is missing or empty.

## 1.0.0rc3 (2026-12-14)

### Removed

- `cliha.dynamic_completion` and `cliha.DynamicCompletionConfig`. The wrapper
  changed nothing: a parameter with a `shell_complete` callback is always asked
  at run time. Pass the callback to Click directly.
- `cliha.is_dynamic_completion`, `cliha.is_dynamic_parameter` and
  `cliha.get_parameter_shell_complete`, which nothing used.
- `cliha.entry_points.resolve_console_script_path`, which nothing used.
- The `ctx` argument of `cliha.resolve_hybrid_config`. Only the marker on the
  root command was ever used for a script, so the walk up parent commands is
  gone.
- The `cliha doctor` command, which checked nothing.
- `cliha._sample_app`, an application for cliha's own tests, is no longer
  installed with the package.

## 1.0.0rc2 (2026-12-11)

### Added

- `cliha.precomputed_values` marks a method of a custom `click.ParamType` that
  returns every value the type completes. The values go into the script as a
  static list, so completing such a parameter no longer starts the application.
- `release` task sequence to ease making new releases.

### Fixed

- The same application now always gives the same script. The names of the help
  option (`-h`, `--help`) used to come out in a different order from run to run.

## 1.0.0rc1 (2026-12-01)

First release candidate.

- Completion scripts for bash, zsh and fish that answer from static tables and
  defer to the application, through Click's own completion protocol, whenever
  they cannot give exactly Click's answer.
- The behaviour is written down in `spec/` and checked against Click 8.1.7 and
  later, in the resolver and in the three shells.
- `cliha.dynamic_completion` and `cliha.dynamic_commands` mark what only the
  running application knows.
