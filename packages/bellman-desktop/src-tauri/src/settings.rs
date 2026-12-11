//! Saved command choices belong to the user, never to an incoming link.
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Settings {
    /// The command of a Workbench outside the application, chosen in Settings.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub external_workbench: Option<Vec<String>>,
    #[serde(default)]
    pub editor_command: Vec<String>,
}

impl Settings {
    /// The settings of the file alone, or the empty settings where no file exists.
    pub fn load(path: &Path) -> Result<Self, String> {
        match fs::read(path) {
            Ok(bytes) => serde_json::from_slice(&bytes)
                .map_err(|e| format!("Cannot read desktop settings: {e}")),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(Self::default()),
            Err(e) => Err(format!("Cannot read desktop settings: {e}")),
        }
    }
    pub fn save(&self, path: &Path) -> Result<(), String> {
        let parent = path.parent().ok_or("The settings path has no directory.")?;
        fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        let temporary = path.with_extension("json.tmp");
        fs::write(
            &temporary,
            serde_json::to_vec_pretty(self).map_err(|e| e.to_string())?,
        )
        .map_err(|e| e.to_string())?;
        // The final write also works where rename cannot replace a file (Windows).
        fs::copy(&temporary, path).map_err(|e| e.to_string())?;
        fs::remove_file(temporary).map_err(|e| e.to_string())?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_command_saved_under_the_earlier_name_selects_nothing() {
        let folder = tempfile::tempdir().unwrap();
        let path = folder.path().join("commands.json");
        fs::write(
            &path,
            r#"{"workbench_command": ["/old/bellman-workbench"], "editor_command": ["code", "--goto"]}"#,
        )
        .unwrap();
        let settings = Settings::load(&path).unwrap();
        assert_eq!(settings.external_workbench, None);
        assert_eq!(settings.editor_command, ["code", "--goto"]);
        settings.save(&path).unwrap();
        let written = fs::read_to_string(&path).unwrap();
        assert!(!written.contains("workbench_command"));
        assert!(!written.contains("external_workbench"));

        let chosen = Settings {
            external_workbench: Some(vec!["/chosen/bellman-workbench".into()]),
            ..Settings::default()
        };
        chosen.save(&path).unwrap();
        assert_eq!(
            Settings::load(&path).unwrap().external_workbench,
            Some(vec!["/chosen/bellman-workbench".to_owned()])
        );
    }

    #[test]
    fn a_missing_file_gives_no_command() {
        let folder = tempfile::tempdir().unwrap();
        let settings = Settings::load(&folder.path().join("commands.json")).unwrap();
        assert_eq!(settings.external_workbench, None);
        assert!(settings.editor_command.is_empty());
    }
}
