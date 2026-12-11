//! The command that starts the Workbench of a model window, the changes of its environment,
//! and the line of versions that the About window shows.
use std::ffi::OsString;
use std::path::{Path, PathBuf};

/// The variable through which a contributor names the command of the Workbench for one launch.
pub const COMMAND_VARIABLE: &str = "BELLMAN_DESKTOP_COMMAND";

/// Inherited variables removed by exact name before the runtime starts.
/// Through `__PYVENV_LAUNCHER__` macOS names the launcher of another Python
/// environment, which the interpreter would then take as its own.
/// Through `OPENSSL_CONF` a configuration can name a provider module, a native library that OpenSSL then loads.
const REMOVED_NAMES: [&str; 6] = [
    "VIRTUAL_ENV",
    "CONDA_PREFIX",
    "__PYVENV_LAUNCHER__",
    "OPENSSL_CONF",
    "OPENSSL_MODULES",
    "OPENSSL_ENGINES",
];

/// Prefixes of inherited variables removed before the runtime starts.
const REMOVED_PREFIXES: [&str; 4] = ["PYTHON", "SOLARA_", "DYLD_", "LD_"];

/// The origin of the command that starts the Workbench.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Source {
    /// The command of `BELLMAN_DESKTOP_COMMAND`, which is never saved.
    Variable,
    /// The command saved in Settings as the external Workbench.
    Saved,
    /// The Python of the runtime inside the application.
    Runtime,
    /// The command `bellman-workbench` of the search path.
    SearchPath,
}

/// Changes to the inherited environment: the removals, then the variables set.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct EnvironmentChanges {
    /// Names of inherited variables to remove.
    pub remove_names: Vec<String>,
    /// Prefixes of the names of inherited variables to remove.
    pub remove_prefixes: Vec<String>,
    /// Variables set after the removals, in order.
    pub set: Vec<(String, String)>,
}

/// The command that starts the Workbench of a model window, its origin and its environment changes.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Launch {
    pub command: Vec<String>,
    pub source: Source,
    pub environment: EnvironmentChanges,
}

impl Launch {
    /// True where the user or a contributor chose the command.
    pub fn is_external(&self) -> bool {
        matches!(self.source, Source::Variable | Source::Saved)
    }

    /// The command as one line of text for the opening screen.
    pub fn command_text(&self) -> String {
        self.command.join(" ")
    }

    /// The sentence added to a failed start, which is absent for the runtime.
    pub fn advice(&self) -> Option<&'static str> {
        match self.source {
            Source::Variable => {
                Some("Correct or remove BELLMAN_DESKTOP_COMMAND, which names this command.")
            }
            Source::Saved => Some("Use Settings → External Workbench… to choose another command."),
            Source::SearchPath => Some(
                "Install bellman-workbench in a Python environment, then use \
                 Settings → External Workbench… to choose its command.",
            ),
            Source::Runtime => None,
        }
    }
}

/// The interpreter file of the runtime inside a resource folder.
pub fn runtime_interpreter(resources: &Path) -> PathBuf {
    let python = resources.join("runtime").join("python");
    if cfg!(windows) {
        python.join("python.exe")
    } else {
        python.join("bin").join("python3")
    }
}

/// True where the resource folder holds the interpreter file of a runtime.
pub fn runtime_present(resources: Option<&Path>) -> bool {
    resources.is_some_and(|folder| runtime_interpreter(folder).is_file())
}

/// A command given as a JSON list of arguments in the variable `name`.
pub fn command_list(name: &str, value: &str) -> Result<Vec<String>, String> {
    let command: Vec<String> = serde_json::from_str(value)
        .map_err(|_| format!("{name} must be a JSON list of command arguments."))?;
    if command
        .first()
        .is_none_or(|program| program.trim().is_empty())
    {
        return Err(format!("{name} must name an executable."));
    }
    Ok(command)
}

/// The command that starts the Workbench, from the value of `BELLMAN_DESKTOP_COMMAND`, the
/// saved external Workbench and the application's resource folder, in that order
/// of precedence; the bare command `bellman-workbench` is the last choice.
pub fn workbench_launch(
    variable: Option<&str>,
    saved: Option<&[String]>,
    resources: Option<&Path>,
) -> Result<Launch, String> {
    if let Some(value) = variable {
        return Ok(Launch {
            command: command_list(COMMAND_VARIABLE, value)?,
            source: Source::Variable,
            environment: EnvironmentChanges::default(),
        });
    }
    if let Some(command) = saved.filter(|command| !command.is_empty()) {
        return Ok(Launch {
            command: command.to_vec(),
            source: Source::Saved,
            environment: EnvironmentChanges::default(),
        });
    }
    if let Some(folder) = resources.filter(|folder| runtime_present(Some(folder))) {
        let interpreter = runtime_interpreter(folder);
        let runtime_resources = folder.join("runtime").join("resources");
        return Ok(Launch {
            command: vec![
                interpreter.to_string_lossy().into_owned(),
                "-m".into(),
                "bellman_workbench.command".into(),
            ],
            source: Source::Runtime,
            environment: EnvironmentChanges {
                remove_names: REMOVED_NAMES.map(String::from).to_vec(),
                remove_prefixes: REMOVED_PREFIXES.map(String::from).to_vec(),
                set: vec![
                    ("PYTHONNOUSERSITE".into(), "1".into()),
                    ("PYTHONDONTWRITEBYTECODE".into(), "1".into()),
                    ("PYTHONSAFEPATH".into(), "1".into()),
                    (
                        "BELLMAN_WORKBENCH_RESOURCES".into(),
                        runtime_resources.to_string_lossy().into_owned(),
                    ),
                ],
            },
        });
    }
    Ok(Launch {
        command: vec!["bellman-workbench".into()],
        source: Source::SearchPath,
        environment: EnvironmentChanges::default(),
    })
}

/// The environment of a child process: the inherited variables without the
/// removed ones, followed by the variables set. Windows compares names
/// without regard to case, and `ignore_case` selects that comparison.
pub fn child_environment(
    inherited: impl IntoIterator<Item = (OsString, OsString)>,
    changes: &EnvironmentChanges,
    ignore_case: bool,
) -> Vec<(OsString, OsString)> {
    let same = |left: &str, right: &str| {
        if ignore_case {
            left.eq_ignore_ascii_case(right)
        } else {
            left == right
        }
    };
    let begins = |name: &str, prefix: &str| {
        name.get(..prefix.len())
            .is_some_and(|head| same(head, prefix))
    };
    let mut variables: Vec<(OsString, OsString)> = inherited
        .into_iter()
        .filter(|(name, _)| {
            let name = name.to_string_lossy();
            !changes
                .remove_names
                .iter()
                .any(|removed| same(&name, removed))
                && !changes
                    .remove_prefixes
                    .iter()
                    .any(|prefix| begins(&name, prefix))
        })
        .collect();
    for (name, value) in &changes.set {
        variables.retain(|(existing, _)| !same(&existing.to_string_lossy(), name));
        variables.push((name.into(), value.into()));
    }
    variables
}

/// The line of the About window, from the text of the runtime's `versions.json`,
/// whose fields `bellman`, `bellman_workbench` and `python` are version strings.
pub fn about_line(versions_json: &str) -> Option<String> {
    let versions: serde_json::Value = serde_json::from_str(versions_json).ok()?;
    let field = |name: &str| {
        versions
            .get(name)?
            .as_str()
            .filter(|version| !version.trim().is_empty())
    };
    Some(format!(
        "bellman {} · bellman-workbench {} · Python {}",
        field("bellman")?,
        field("bellman_workbench")?,
        field("python")?
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn resource_folder_with_runtime() -> tempfile::TempDir {
        let folder = tempfile::tempdir().unwrap();
        let interpreter = runtime_interpreter(folder.path());
        std::fs::create_dir_all(interpreter.parent().unwrap()).unwrap();
        std::fs::write(&interpreter, "").unwrap();
        folder
    }

    fn saved() -> Vec<String> {
        vec!["/saved/bellman-workbench".into()]
    }

    #[test]
    fn the_variable_comes_before_a_saved_choice_and_the_runtime() {
        let resources = resource_folder_with_runtime();
        let launch = workbench_launch(
            Some(r#"["/variable/python", "-m", "bellman_workbench.command"]"#),
            Some(&saved()),
            Some(resources.path()),
        )
        .unwrap();
        assert_eq!(launch.source, Source::Variable);
        assert_eq!(
            launch.command,
            ["/variable/python", "-m", "bellman_workbench.command"]
        );
        assert_eq!(launch.environment, EnvironmentChanges::default());
        assert!(launch.is_external());
        assert!(launch.advice().unwrap().contains("BELLMAN_DESKTOP_COMMAND"));
        assert!(workbench_launch(Some("not a list"), None, None)
            .unwrap_err()
            .contains("JSON list"));
        assert!(workbench_launch(Some(r#"[""]"#), None, None)
            .unwrap_err()
            .contains("name an executable"));
        assert!(workbench_launch(Some(r#"[" "]"#), None, None)
            .unwrap_err()
            .contains("name an executable"));
    }

    #[test]
    fn a_saved_choice_comes_before_the_runtime() {
        let resources = resource_folder_with_runtime();
        let launch = workbench_launch(None, Some(&saved()), Some(resources.path())).unwrap();
        assert_eq!(launch.source, Source::Saved);
        assert_eq!(launch.command, saved());
        assert_eq!(launch.environment, EnvironmentChanges::default());
        assert_eq!(launch.command_text(), "/saved/bellman-workbench");
        assert!(launch.is_external());
        assert!(launch
            .advice()
            .unwrap()
            .contains("Settings → External Workbench…"));
    }

    #[test]
    fn the_runtime_is_used_where_no_command_is_chosen() {
        let resources = resource_folder_with_runtime();
        let empty: Vec<String> = Vec::new();
        let launch = workbench_launch(None, Some(&empty), Some(resources.path())).unwrap();
        assert_eq!(launch.source, Source::Runtime);
        let python = resources.path().join("runtime").join("python");
        let interpreter = if cfg!(windows) {
            python.join("python.exe")
        } else {
            python.join("bin").join("python3")
        };
        assert_eq!(runtime_interpreter(resources.path()), interpreter);
        assert_eq!(
            launch.command,
            [
                runtime_interpreter(resources.path())
                    .to_string_lossy()
                    .into_owned(),
                "-m".into(),
                "bellman_workbench.command".into(),
            ]
        );
        let resources_variable = resources
            .path()
            .join("runtime")
            .join("resources")
            .to_string_lossy()
            .into_owned();
        assert_eq!(
            launch.environment.set,
            [
                ("PYTHONNOUSERSITE".to_owned(), "1".to_owned()),
                ("PYTHONDONTWRITEBYTECODE".to_owned(), "1".to_owned()),
                ("PYTHONSAFEPATH".to_owned(), "1".to_owned()),
                ("BELLMAN_WORKBENCH_RESOURCES".to_owned(), resources_variable),
            ]
        );
        assert!(!launch.is_external());
        assert_eq!(launch.advice(), None);
    }

    #[test]
    fn the_search_path_command_is_used_without_a_runtime() {
        let without_runtime = tempfile::tempdir().unwrap();
        for resources in [None, Some(without_runtime.path())] {
            let launch = workbench_launch(None, None, resources).unwrap();
            assert_eq!(launch.source, Source::SearchPath);
            assert_eq!(launch.command, ["bellman-workbench"]);
            assert_eq!(launch.environment, EnvironmentChanges::default());
            assert!(!launch.is_external());
            assert!(launch
                .advice()
                .unwrap()
                .contains("Settings → External Workbench…"));
        }
        assert!(!runtime_present(Some(without_runtime.path())));
        std::fs::create_dir_all(runtime_interpreter(without_runtime.path())).unwrap();
        assert!(!runtime_present(Some(without_runtime.path())));
    }

    #[test]
    fn the_runtime_environment_drops_inherited_python_variables_then_sets_its_own() {
        let resources = resource_folder_with_runtime();
        let mut changes = workbench_launch(None, None, Some(resources.path()))
            .unwrap()
            .environment;
        changes.set.push(("PYTHONUNBUFFERED".into(), "1".into()));
        let inherited = [
            ("PYTHONPATH", "/false/workbench"),
            ("PYTHONHOME", "/other/python"),
            ("PYTHONNOUSERSITE", "0"),
            ("SOLARA_APP", "other"),
            ("DYLD_LIBRARY_PATH", "/other/lib"),
            ("LD_PRELOAD", "/other/lib.so"),
            ("VIRTUAL_ENV", "/other/venv"),
            ("CONDA_PREFIX", "/other/conda"),
            ("__PYVENV_LAUNCHER__", "/other/venv/bin/python"),
            ("OPENSSL_CONF", "/other/openssl.cnf"),
            ("OPENSSL_MODULES", "/other/modules"),
            ("OPENSSL_ENGINES", "/other/engines"),
            ("HOME", "/other/home"),
            ("PATH", "/usr/bin"),
            ("VIRTUAL_ENV_PROMPT", "kept"),
        ]
        .map(|(name, value)| (OsString::from(name), OsString::from(value)));
        let names = |variables: &[(OsString, OsString)]| -> Vec<String> {
            variables
                .iter()
                .map(|(name, value)| {
                    format!("{}={}", name.to_string_lossy(), value.to_string_lossy())
                })
                .collect()
        };
        let resources_variable = format!(
            "BELLMAN_WORKBENCH_RESOURCES={}",
            resources.path().join("runtime").join("resources").display()
        );
        let expected = [
            "HOME=/other/home",
            "PATH=/usr/bin",
            "VIRTUAL_ENV_PROMPT=kept",
            "PYTHONNOUSERSITE=1",
            "PYTHONDONTWRITEBYTECODE=1",
            "PYTHONSAFEPATH=1",
            &resources_variable,
            "PYTHONUNBUFFERED=1",
        ];
        assert_eq!(
            names(&child_environment(inherited.clone(), &changes, false)),
            expected
        );

        let mixed_case = [
            ("PythonPath", "/false/workbench"),
            ("Path", "C:\\Windows"),
            ("virtual_env", "C:\\other\\venv"),
            ("Dyld_Insert_Libraries", "other"),
        ]
        .map(|(name, value)| (OsString::from(name), OsString::from(value)));
        let ignoring_case = names(&child_environment(mixed_case.clone(), &changes, true));
        assert_eq!(ignoring_case[0], "Path=C:\\Windows");
        assert_eq!(ignoring_case.len(), 1 + changes.set.len());
        let with_case = names(&child_environment(mixed_case, &changes, false));
        assert!(with_case.contains(&"PythonPath=/false/workbench".to_owned()));
    }

    #[test]
    fn an_external_command_keeps_the_inherited_environment() {
        let inherited = vec![(OsString::from("PYTHONPATH"), OsString::from("/mine"))];
        assert_eq!(
            child_environment(inherited.clone(), &EnvironmentChanges::default(), false),
            inherited
        );
    }

    #[test]
    fn the_about_line_names_the_three_versions() {
        let versions = r#"{
            "application": "0.1.0",
            "bellman": "0.1.7",
            "bellman_workbench": "0.1.0",
            "python": "3.12.16",
            "distributions": [{"name": "solara", "version": "1.62.1", "tags": [], "macos": null}]
        }"#;
        assert_eq!(
            about_line(versions).as_deref(),
            Some("bellman 0.1.7 · bellman-workbench 0.1.0 · Python 3.12.16")
        );
        assert_eq!(
            about_line(r#"{"bellman": "0.1.7", "python": "3.12.16"}"#),
            None
        );
        assert_eq!(
            about_line(r#"{"bellman": "0.1.7", "bellman_workbench": 1, "python": "3.12.16"}"#),
            None
        );
        assert_eq!(about_line("not JSON"), None);
        assert_eq!(
            about_line(r#"{"bellman": " ", "bellman_workbench": "0.1.0", "python": "3.12.16"}"#),
            None
        );
    }

    #[test]
    fn a_set_variable_replaces_an_inherited_one_of_the_same_name() {
        let changes = EnvironmentChanges {
            set: vec![("NO_COLOR".into(), "1".into())],
            ..EnvironmentChanges::default()
        };
        for (name, ignore_case) in [("NO_COLOR", false), ("no_color", true)] {
            let result = child_environment(
                [(OsString::from(name), OsString::from("0"))],
                &changes,
                ignore_case,
            );
            assert_eq!(result, [(OsString::from("NO_COLOR"), OsString::from("1"))]);
        }
    }
}
