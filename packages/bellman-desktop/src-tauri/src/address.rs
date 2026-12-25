//! Addresses contain model locations, never commands.
use serde::Serialize;
use std::{
    collections::HashMap,
    path::{Component, Path, PathBuf},
};
use url::Url;

// The folder of a model's own files, which opens as the model folder above it.
const DECLARATION: &str = "declaration";

/// The model folder above `folder` where `folder` is a declaration folder: a folder named
/// `declaration` that holds at its top a recipe (`spec*.yml`), a trellis file
/// (`trellis*.yml`) or a folder `stages`. A declaration folder whose parent has no name, a
/// drive root or `/`, opens as itself.
pub fn model_of_declaration(folder: &Path) -> Option<&Path> {
    if folder.file_name()? != DECLARATION {
        return None;
    }
    let parent = folder.parent().filter(|parent| parent.file_name().is_some())?;
    let entries = std::fs::read_dir(folder).ok()?;
    let declares = entries.flatten().any(|entry| {
        let name = entry.file_name();
        let name = name.to_string_lossy();
        let path = entry.path();
        if name == "stages" {
            return path.is_dir();
        }
        (name.starts_with("spec") || name.starts_with("trellis"))
            && name.ends_with(".yml")
            && path.is_file()
    });
    declares.then_some(parent)
}

/// The model folder of the nearest declaration folder at or above `folder`. The search
/// stops without a model at a folder that is itself a model folder, one holding its own
/// declaration folder.
pub fn model_above(folder: &Path) -> Option<&Path> {
    for ancestor in folder.ancestors() {
        if let Some(model) = model_of_declaration(ancestor) {
            return Some(model);
        }
        if model_of_declaration(&ancestor.join(DECLARATION)).is_some() {
            return None;
        }
    }
    None
}

/// The path of the file `target` from its ancestor `base`, its parts joined by `/`.
fn path_from(target: &Path, base: &Path) -> Result<String, String> {
    Ok(target
        .strip_prefix(base)
        .expect("an ancestor of the file")
        .iter()
        .map(|part| part.to_str())
        .collect::<Option<Vec<_>>>()
        .ok_or("The file path is not valid UTF-8.")?
        .join("/"))
}

#[derive(Clone, Debug, Serialize, PartialEq)]
pub struct OpenRequest {
    #[serde(skip)]
    pub folder: PathBuf,
    pub file: Option<String>,
    pub line: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub r#box: Option<String>,
}

impl OpenRequest {
    pub fn from_url(value: &str) -> Result<Self, String> {
        let url = Url::parse(value).map_err(|_| "The Workbench link is not a URL.")?;
        if url.scheme() != "bellman"
            || url.host_str() != Some("open")
            || !matches!(url.path(), "" | "/")
            || url.port().is_some()
            || !url.username().is_empty()
            || url.password().is_some()
            || url.fragment().is_some()
        {
            return Err("Expected bellman://open?folder=…&file=…&line=….".into());
        }
        let mut fields = HashMap::new();
        for (key, value) in url.query_pairs() {
            if !["folder", "file", "line", "box"].contains(&key.as_ref())
                || fields.insert(key.to_string(), value.to_string()).is_some()
            {
                return Err("The Workbench link has an unknown or repeated parameter.".into());
            }
        }
        let folder = fields
            .get("folder")
            .ok_or("The Workbench link needs a folder.")?;
        let file = fields
            .get("file")
            .ok_or("The Workbench link needs a file.")?;
        let line = fields
            .get("line")
            .ok_or("The Workbench link needs a line.")?;
        if line.is_empty() || !line.bytes().all(|c| c.is_ascii_digit()) {
            return Err("The line must be a positive integer.".into());
        }
        let line = line.parse::<u32>().map_err(|_| "The line is too large.")?;
        if line == 0 || line > 2_147_483_647 {
            return Err("The line must be a positive integer.".into());
        }
        Self::checked(
            Path::new(folder),
            Some(file),
            line,
            fields.get("box").cloned(),
        )
    }

    pub fn from_path(path: &Path) -> Result<Self, String> {
        let path = path
            .canonicalize()
            .map_err(|e| format!("Cannot open {}: {e}", path.display()))?;
        if path.is_dir() {
            return Self::checked(&path, None, 1, None);
        }
        let name = path
            .file_name()
            .and_then(|s| s.to_str())
            .ok_or("The file name is not valid UTF-8.")?;
        if path.extension().and_then(|s| s.to_str()) != Some("bl")
            && !(name == "spec.yml" || name.starts_with("spec.") && name.ends_with(".yml"))
            && !(name.starts_with("trellis") && name.ends_with(".yml"))
        {
            return Err("Choose a .bl stage file, a spec.yml recipe or a trellis file.".into());
        }
        let parent = path.parent().ok_or("The file has no folder.")?;
        Self::checked(parent, Some(name), 1, None)
    }

    fn checked(
        folder: &Path,
        file: Option<&str>,
        line: u32,
        node: Option<String>,
    ) -> Result<Self, String> {
        if !folder.is_absolute() {
            return Err("The model folder must be an absolute path.".into());
        }
        let folder = folder
            .canonicalize()
            .map_err(|e| format!("Cannot open the model folder: {e}"))?;
        if !folder.is_dir() {
            return Err("The model folder is not a directory.".into());
        }
        let mut target = None;
        if let Some(file) = file {
            let relative = Path::new(file);
            if file.is_empty()
                || file.contains('\\')
                || relative.is_absolute()
                || relative.components().any(|c| {
                    matches!(
                        c,
                        Component::ParentDir | Component::RootDir | Component::Prefix(_)
                    )
                })
            {
                return Err(
                    "The linked file must be a relative path inside the model folder.".into(),
                );
            }
            let path = folder
                .join(relative)
                .canonicalize()
                .map_err(|e| format!("Cannot open the linked file: {e}"))?;
            if !path.starts_with(&folder) || !path.is_file() {
                return Err("The linked file must be a file inside the model folder.".into());
            }
            target = Some(path);
        }
        if node
            .as_ref()
            .is_some_and(|s| s.is_empty() || s.len() > 4096)
        {
            return Err("The box name is empty or too long.".into());
        }
        // A declaration folder opens as its model folder. A file inside a declaration folder,
        // at any depth, opens in the model folder of the nearest such folder, with the path
        // from there; the search starts from the file's own folder, which may lie below the
        // requested folder.
        let (folder, file) = match (file, target) {
            (Some(file), Some(target)) => {
                let own = target.parent().expect("a file inside the model folder");
                match model_above(own) {
                    Some(model) => (model.to_path_buf(), Some(path_from(&target, model)?)),
                    // No declaration folder holds the file below a model folder: a requested
                    // folder that is itself a declaration folder still opens as its model folder.
                    None => match model_of_declaration(&folder).map(Path::to_path_buf) {
                        Some(model) => {
                            let path = path_from(&target, &model)?;
                            (model, Some(path))
                        }
                        None => (folder, Some(file.to_owned())),
                    },
                }
            }
            _ => match model_of_declaration(&folder).map(Path::to_path_buf) {
                Some(model) => (model, None),
                None => (folder, None),
            },
        };
        Ok(Self {
            folder,
            file,
            line,
            r#box: node,
        })
    }

    pub fn page_url(&self, port: u16) -> Url {
        let mut url = Url::parse(&format!("http://127.0.0.1:{port}/")).expect("loopback URL");
        if let Some(file) = &self.file {
            url.query_pairs_mut()
                .append_pair("file", file)
                .append_pair("line", &self.line.to_string());
            if let Some(node) = &self.r#box {
                url.query_pairs_mut().append_pair("box", node);
            }
        }
        url
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn link(folder: &Path, file: &str, line: &str) -> String {
        let mut url = Url::parse("bellman://open").unwrap();
        url.query_pairs_mut()
            .append_pair("folder", folder.to_str().unwrap())
            .append_pair("file", file)
            .append_pair("line", line);
        url.into()
    }
    #[test]
    fn encoded_paths_and_page_location_are_preserved() {
        let directory = tempfile::tempdir().unwrap();
        let file = "cons & ρ #1.bl";
        std::fs::write(directory.path().join(file), "model").unwrap();
        let request = OpenRequest::from_url(&link(directory.path(), file, "21")).unwrap();
        assert_eq!(request.file.as_deref(), Some(file));
        let page = request.page_url(9876);
        assert_eq!(
            page.query_pairs().find(|(k, _)| k == "file").unwrap().1,
            file
        );
        assert_eq!(request.line, 21);
    }
    #[test]
    fn malformed_and_repeated_fields_are_refused() {
        let directory = tempfile::tempdir().unwrap();
        std::fs::write(directory.path().join("cons.bl"), "model").unwrap();
        for line in ["0", "-1", "1.5", "NaN", "2147483648", "4294967296", "+1"] {
            assert!(OpenRequest::from_url(&link(directory.path(), "cons.bl", line)).is_err());
        }
        let good = link(directory.path(), "cons.bl", "1");
        for tail in ["&line=2", "&command=rm", "#fragment"] {
            assert!(OpenRequest::from_url(&(good.clone() + tail)).is_err());
        }
        assert!(OpenRequest::from_url(&good.replace("bellman://open", "https://open")).is_err());
    }
    #[test]
    fn parent_paths_and_symlink_escapes_are_refused() {
        let directory = tempfile::tempdir().unwrap();
        assert!(OpenRequest::from_url(&link(directory.path(), "../outside.bl", "1")).is_err());
        assert!(OpenRequest::from_url(&link(directory.path(), "/tmp/outside.bl", "1")).is_err());
        #[cfg(unix)]
        {
            let other = tempfile::NamedTempFile::new().unwrap();
            std::os::unix::fs::symlink(other.path(), directory.path().join("escape.bl")).unwrap();
            assert!(OpenRequest::from_url(&link(directory.path(), "escape.bl", "1")).is_err());
        }
    }
    #[test]
    fn folders_and_recipes_open_without_claiming_other_yaml() {
        let directory = tempfile::tempdir().unwrap();
        assert_eq!(OpenRequest::from_path(directory.path()).unwrap().file, None);
        for name in [
            "spec.yml",
            "spec.baseline.yml",
            "trellis.yml",
            "trellis.natural.baseline.yml",
            "cons.bl",
        ] {
            let path = directory.path().join(name);
            std::fs::write(&path, "model").unwrap();
            assert_eq!(
                OpenRequest::from_path(&path).unwrap().file.as_deref(),
                Some(name)
            );
        }
        let path = directory.path().join("unrelated.yml");
        std::fs::write(&path, "document").unwrap();
        assert!(OpenRequest::from_path(&path).is_err());
    }
    // A model folder `cons-port` whose declaration folder holds a recipe and a stage file.
    fn cons_port(directory: &Path) -> PathBuf {
        let model = directory.canonicalize().unwrap().join("cons-port");
        std::fs::create_dir_all(model.join("declaration/stages/cons")).unwrap();
        std::fs::write(model.join("declaration/stages/cons/cons.bl"), "model").unwrap();
        std::fs::write(model.join("declaration/spec.cons-port.yml"), "recipe").unwrap();
        model
    }
    // The folder and the file of the open request for `path`.
    fn opened(path: &Path) -> (PathBuf, Option<String>) {
        let request = OpenRequest::from_path(path).unwrap();
        (request.folder, request.file)
    }
    #[test]
    fn a_declaration_folder_is_named_declaration_and_holds_a_recipe_trellis_or_stages() {
        let directory = tempfile::tempdir().unwrap();
        let root = directory.path();
        for held in ["spec.cons-port.yml", "trellis.yml", "stages"] {
            let model = root.join(held);
            let declaration = model.join("declaration");
            std::fs::create_dir_all(&declaration).unwrap();
            if held == "stages" {
                std::fs::create_dir(declaration.join(held)).unwrap();
            } else {
                std::fs::write(declaration.join(held), "model").unwrap();
            }
            assert_eq!(model_of_declaration(&declaration), Some(model.as_path()));
        }
        let empty = root.join("empty/declaration");
        std::fs::create_dir_all(empty.join("notes")).unwrap();
        std::fs::write(empty.join("README.md"), "notes").unwrap();
        std::fs::create_dir(empty.join("spec.yml")).unwrap();
        assert_eq!(model_of_declaration(&empty), None);
        let other = root.join("other");
        std::fs::create_dir_all(other.join("stages")).unwrap();
        assert_eq!(model_of_declaration(&other), None);
    }
    #[test]
    fn a_declaration_folder_whose_parent_has_no_name_opens_as_itself() {
        // `x/..` has no name, as a drive root or `/` has none.
        let directory = tempfile::tempdir().unwrap();
        let root = directory.path();
        std::fs::create_dir_all(root.join("x")).unwrap();
        std::fs::create_dir_all(root.join("declaration/stages")).unwrap();
        std::fs::write(root.join("declaration/spec.yml"), "recipe").unwrap();
        assert!(model_of_declaration(&root.join("declaration")).is_some());
        assert_eq!(model_of_declaration(&root.join("x/../declaration")), None);
        assert_eq!(model_of_declaration(Path::new("/declaration")), None);
    }
    #[test]
    fn a_declaration_folder_and_the_files_inside_it_open_the_model_folder() {
        let directory = tempfile::tempdir().unwrap();
        let model = cons_port(directory.path());
        let declaration = model.join("declaration");
        assert_eq!(opened(&declaration), (model.clone(), None));
        for file in ["spec.cons-port.yml", "stages/cons/cons.bl"] {
            let expected = Some(format!("declaration/{file}"));
            assert_eq!(opened(&declaration.join(file)), (model.clone(), expected));
        }
        let linked = link(&declaration, "stages/cons/cons.bl", "3");
        let request = OpenRequest::from_url(&linked).unwrap();
        assert_eq!(request.folder, model);
        assert_eq!(
            request.file.as_deref(),
            Some("declaration/stages/cons/cons.bl")
        );
        assert_eq!(request.line, 3);
    }
    #[test]
    fn a_link_whose_folder_lies_inside_a_declaration_folder_opens_the_model_folder() {
        let directory = tempfile::tempdir().unwrap();
        let model = cons_port(directory.path());
        for (folder, file) in [
            ("declaration/stages/cons", "cons.bl"),
            ("declaration/stages", "cons/cons.bl"),
            ("", "declaration/stages/cons/cons.bl"),
        ] {
            let request = OpenRequest::from_url(&link(&model.join(folder), file, "3")).unwrap();
            assert_eq!(request.folder, model);
            assert_eq!(
                request.file.as_deref(),
                Some("declaration/stages/cons/cons.bl")
            );
            assert_eq!(request.line, 3);
        }
    }
    #[test]
    fn a_link_whose_folder_lies_above_the_model_opens_the_model_folder() {
        let directory = tempfile::tempdir().unwrap();
        let model = cons_port(directory.path());
        std::fs::write(model.join("draft.bl"), "model").unwrap();
        let above = model.parent().unwrap();
        let stage = "cons-port/declaration/stages/cons/cons.bl";
        let request = OpenRequest::from_url(&link(above, stage, "3")).unwrap();
        assert_eq!(request.folder, model);
        assert_eq!(
            request.file.as_deref(),
            Some("declaration/stages/cons/cons.bl")
        );
        assert_eq!(request.line, 3);
        let draft = OpenRequest::from_url(&link(above, "cons-port/draft.bl", "1")).unwrap();
        assert_eq!(draft.folder, above);
        assert_eq!(draft.file.as_deref(), Some("cons-port/draft.bl"));
    }
    #[test]
    fn a_model_nested_in_another_models_declaration_folder_opens_as_itself() {
        let directory = tempfile::tempdir().unwrap();
        let root = directory.path().canonicalize().unwrap();
        let outer = root.join("outer");
        std::fs::create_dir_all(outer.join("declaration/stages")).unwrap();
        std::fs::write(outer.join("declaration/spec.yml"), "recipe").unwrap();
        let inner = cons_port(&outer.join("declaration"));
        std::fs::write(inner.join("draft.bl"), "model").unwrap();
        let stage = "declaration/stages/cons/cons.bl";
        let request = OpenRequest::from_url(&link(&inner, stage, "3")).unwrap();
        assert_eq!(request.folder, inner);
        assert_eq!(request.file.as_deref(), Some(stage));
        assert_eq!(opened(&inner.join(stage)), (inner.clone(), Some(stage.to_owned())));
        let draft = (inner.clone(), Some("draft.bl".to_owned()));
        assert_eq!(opened(&inner.join("draft.bl")), draft);
        // a link whose folder is the outer declaration folder opens the outer model folder
        let nested = "cons-port/draft.bl";
        let through = OpenRequest::from_url(&link(&outer.join("declaration"), nested, "1")).unwrap();
        assert_eq!(through.folder, outer);
        assert_eq!(
            through.file.as_deref(),
            Some("declaration/cons-port/draft.bl")
        );
    }
    #[test]
    fn a_file_outside_every_declaration_folder_opens_its_own_folder() {
        let directory = tempfile::tempdir().unwrap();
        let model = cons_port(directory.path());
        for folder in ["drafts/stages", "notes/declaration"] {
            let folder = model.join(folder);
            std::fs::create_dir_all(&folder).unwrap();
            std::fs::write(folder.join("cons.bl"), "model").unwrap();
            let own = (folder.clone(), Some("cons.bl".to_owned()));
            assert_eq!(opened(&folder.join("cons.bl")), own);
        }
    }
}
