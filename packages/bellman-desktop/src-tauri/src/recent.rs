//! Recently opened model folders, stored separately from executable commands.
use crate::address::model_above;
use serde::{Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
};

const MAX_PROJECTS: usize = 8;

/// The path of a recent folder as its entry prints it, the home folder written as `~`.
pub fn shown_path(folder: &Path, home: Option<&Path>) -> String {
    match home.and_then(|home| folder.strip_prefix(home).ok()) {
        Some(inside) if inside.as_os_str().is_empty() => "~".into(),
        Some(inside) => Path::new("~").join(inside).to_string_lossy().into_owned(),
        None if cfg!(windows) => without_verbatim_prefix(&folder.to_string_lossy()),
        None => folder.to_string_lossy().into_owned(),
    }
}

/// A Windows path without the verbatim prefix `\\?\` that canonicalizing gives it.
fn without_verbatim_prefix(path: &str) -> String {
    if let Some(share) = path.strip_prefix(r"\\?\UNC\") {
        format!(r"\\{share}")
    } else {
        path.strip_prefix(r"\\?\").unwrap_or(path).to_owned()
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(transparent)]
pub struct RecentProjects(Vec<PathBuf>);

impl RecentProjects {
    pub fn load(path: &Path) -> Self {
        let paths: Vec<PathBuf> = fs::read(path)
            .ok()
            .and_then(|bytes| serde_json::from_slice(&bytes).ok())
            .unwrap_or_default();
        let mut folders = Vec::new();
        for path in paths.into_iter().filter(|path| path.is_absolute()) {
            // Keep missing folders visible so opening them can explain the failure.
            let folder = path.canonicalize().unwrap_or(path);
            // A stored folder inside a declaration folder, at any depth, becomes the model
            // folder of the nearest such folder.
            let folder = model_above(&folder)
                .map(Path::to_path_buf)
                .unwrap_or(folder);
            if !folders.contains(&folder) {
                folders.push(folder);
            }
            if folders.len() == MAX_PROJECTS {
                break;
            }
        }
        Self(folders)
    }

    pub fn folders(&self) -> &[PathBuf] {
        &self.0
    }

    pub fn record(&mut self, folder: &Path) -> Result<(), String> {
        let folder = folder.canonicalize().map_err(|error| error.to_string())?;
        if !folder.is_dir() {
            return Err("The recent project is not a directory.".into());
        }
        // A folder inside a declaration folder is recorded as its model folder, as `load`
        // reads a stored one.
        let folder = model_above(&folder)
            .map(Path::to_path_buf)
            .unwrap_or(folder);
        self.0.retain(|existing| existing != &folder);
        self.0.insert(0, folder);
        self.0.truncate(MAX_PROJECTS);
        Ok(())
    }

    pub fn save(&self, path: &Path) -> Result<(), String> {
        let parent = path
            .parent()
            .ok_or("The recent-project file has no directory.")?;
        fs::create_dir_all(parent).map_err(|error| error.to_string())?;
        fs::write(
            path,
            serde_json::to_vec_pretty(self).map_err(|error| error.to_string())?,
        )
        .map_err(|error| error.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reopening_a_folder_moves_it_first_without_duplicates_and_keeps_eight() {
        let directory = tempfile::tempdir().unwrap();
        let mut recent = RecentProjects::default();
        for index in 0..10 {
            let folder = directory.path().join(format!("model-{index}"));
            fs::create_dir(&folder).unwrap();
            recent.record(&folder).unwrap();
        }
        let reopened = directory.path().join("model-4");
        recent.record(&reopened.join(".")).unwrap();
        let expected: Vec<_> = [4, 9, 8, 7, 6, 5, 3, 2]
            .iter()
            .map(|index| {
                directory
                    .path()
                    .join(format!("model-{index}"))
                    .canonicalize()
                    .unwrap()
            })
            .collect();
        assert_eq!(recent.folders(), expected);
        let history = directory.path().join("config/recent-projects.json");
        recent.save(&history).unwrap();
        assert_eq!(RecentProjects::load(&history).folders(), expected);
    }

    #[test]
    fn missing_or_malformed_history_does_not_prevent_recording_a_project() {
        let directory = tempfile::tempdir().unwrap();
        let history = directory.path().join("recent-projects.json");
        assert!(RecentProjects::load(&history).folders().is_empty());
        for contents in ["{broken", "{\"commands\":[]}", "[42]"] {
            fs::write(&history, contents).unwrap();
            let mut recent = RecentProjects::load(&history);
            assert!(recent.folders().is_empty());
            recent.record(directory.path()).unwrap();
            recent.save(&history).unwrap();
            assert_eq!(RecentProjects::load(&history).folders(), recent.folders());
        }
    }

    #[test]
    fn loading_limits_and_deduplicates_history_without_removing_missing_folders() {
        let directory = tempfile::tempdir().unwrap();
        let missing = directory
            .path()
            .canonicalize()
            .unwrap()
            .join("removed-model");
        let mut folders = vec![PathBuf::from("relative"), missing.clone(), missing.clone()];
        folders.extend((0..12).map(|index| directory.path().join(format!("missing-{index}"))));
        let history = directory.path().join("recent-projects.json");
        fs::write(&history, serde_json::to_vec(&folders).unwrap()).unwrap();
        let recent = RecentProjects::load(&history);
        assert_eq!(recent.folders().len(), 8);
        assert_eq!(recent.folders()[0], missing);
        assert_eq!(recent.folders()[1..], folders[3..10]);
    }

    #[test]
    fn loading_replaces_a_declaration_folder_by_its_model_folder_and_keeps_the_earlier_entry() {
        let directory = tempfile::tempdir().unwrap();
        let root = directory.path().canonicalize().unwrap();
        let (model, other) = (root.join("cons-port"), root.join("buffer-stock"));
        fs::create_dir_all(model.join("declaration/stages/cons")).unwrap();
        fs::create_dir_all(other.join("declaration")).unwrap();
        fs::write(other.join("declaration/trellis.natural.yml"), "trellis").unwrap();
        let plain = root.join("notes/declaration");
        fs::create_dir_all(&plain).unwrap();
        let stored = vec![
            other.clone(),
            model.join("declaration/stages/cons"),
            model.join("declaration"),
            model.join("declaration/stages"),
            other.join("declaration"),
            model.clone(),
            plain.clone(),
        ];
        let history = root.join("recent-projects.json");
        fs::write(&history, serde_json::to_vec(&stored).unwrap()).unwrap();
        let recent = RecentProjects::load(&history);
        assert_eq!(recent.folders(), [other, model, plain]);
    }

    #[test]
    fn recording_a_folder_inside_a_declaration_folder_records_its_model_folder() {
        let directory = tempfile::tempdir().unwrap();
        let root = directory.path().canonicalize().unwrap();
        let model = root.join("cons-port");
        fs::create_dir_all(model.join("declaration/stages/cons")).unwrap();
        let mut recent = RecentProjects::default();
        recent.record(&model.join("declaration/stages/cons")).unwrap();
        recent.record(&model.join("declaration")).unwrap();
        assert_eq!(recent.folders(), [model.clone()]);
        let history = root.join("recent-projects.json");
        recent.save(&history).unwrap();
        assert_eq!(RecentProjects::load(&history).folders(), [model]);
    }

    #[cfg(unix)]
    #[test]
    fn a_shown_path_writes_the_home_folder_as_a_tilde() {
        let home = Path::new("/home/an");
        let model = home.join("Research/cons-port");
        assert_eq!(shown_path(&model, Some(home)), "~/Research/cons-port");
        assert_eq!(shown_path(home, Some(home)), "~");
        let outside = Path::new("/Volumes/cons-port");
        assert_eq!(shown_path(outside, Some(home)), "/Volumes/cons-port");
        assert_eq!(shown_path(&model, None), model.to_string_lossy());
        let neighbour = Path::new("/home/anne/m");
        assert_eq!(shown_path(neighbour, Some(home)), "/home/anne/m");
    }

    #[test]
    fn a_shown_windows_path_has_no_verbatim_prefix() {
        let cases = [
            (r"\\?\D:\Models\cons-port", r"D:\Models\cons-port"),
            (r"\\?\UNC\server\share\cons-port", r"\\server\share\cons-port"),
            (r"D:\Models\cons-port", r"D:\Models\cons-port"),
        ];
        for (canonical, shown) in cases {
            assert_eq!(without_verbatim_prefix(canonical), shown);
        }
        #[cfg(windows)]
        {
            let home = Path::new(r"\\?\C:\Users\an");
            let outside = Path::new(r"\\?\D:\Models\cons-port");
            assert_eq!(shown_path(outside, Some(home)), r"D:\Models\cons-port");
        }
    }
}
