use clap::Parser;
use clap::Subcommand;
use env_logger::Env;
use log::debug;
use log::info;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::process::Command;

/// Philosophy: Keep Things Simple and Clear
///
/// This tool is designed to be predictable and reliable. It keeps one source of truth:
/// the config file at ~/.config/dotsync.json. No surprises, no silent updates.
/// The idea is to eliminate confusion about what's installed where and what will happen next.
///
/// The workflow is straightforward: create your config file, run `init` to clone your
/// dotfiles and create symlinks, and run `refresh` whenever you change the config to
/// re-sync. `destroy` removes the symlinks when you need a clean slate. This might sound
/// rigid, but it actually prevents the messy situations that happen when you have
/// half-applied configurations or conflicting setups fighting each other.
///
/// It's built with the everyday scenario in mind: you're setting up a new machine and
/// you want to get your dotfiles in place quickly without wondering
/// "wait, is this going to break something?" The backup happens before we touch anything,
/// so you've always got a snapshot of your original state to fall back on.
///
/// Bottom line: this is straightforward provisioning, not a package manager. Do one thing,
/// do it well, know what's going to happen before you run it.

#[derive(Serialize, Deserialize, Debug)]
struct Config {
    url: String,

    #[serde(skip_serializing_if = "Option::is_none")]
    branch: Option<String>,

    path: String,
    backup_path: String,
    profiles: HashMap<String, Vec<String>>,

    #[serde(skip_serializing_if = "Option::is_none")]
    active_profile: Option<String>,
}

#[derive(Serialize, Deserialize, Debug, Clone, Copy)]
enum SourceType {
    Zip,
    GitHttps,
    GitSsh,
}

impl std::fmt::Display for SourceType {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            SourceType::Zip => write!(f, "zip"),
            SourceType::GitHttps => write!(f, "git-https"),
            SourceType::GitSsh => write!(f, "git-ssh"),
        }
    }
}

fn detect_source_type(url: &str) -> SourceType {
    if url.contains("/archive/") || url.contains("/zipball/") || url.contains("/releases/download/")
    {
        return SourceType::Zip;
    }

    if url.starts_with("git@") || url.starts_with("ssh://") {
        return SourceType::GitSsh;
    }

    SourceType::GitHttps
}

impl Config {
    const CONFIG_FILE_PATH: &'static str = "~/.config/dotsync.json";

    fn read() -> Result<Config, Box<dyn std::error::Error>> {
        let path = expand_home(Self::CONFIG_FILE_PATH);
        let content = fs::read_to_string(&path).map_err(|e| {
            if e.kind() == std::io::ErrorKind::NotFound {
                format!(
                    "config file not found at {}. create it with your dotfiles configuration.",
                    path.display()
                )
            } else {
                format!("failed to read config file at {}: {}", path.display(), e)
            }
        })?;
        let config = serde_json::from_str(&content)
            .map_err(|e| format!("failed to parse config file at {}: {}", path.display(), e))?;
        debug!("config file read successfully");
        Ok(config)
    }

    fn write(&self) -> Result<(), Box<dyn std::error::Error>> {
        let path = expand_home(Self::CONFIG_FILE_PATH);

        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }

        let json = serde_json::to_string_pretty(self)?;
        fs::write(&path, json)?;
        debug!("config file written");
        Ok(())
    }

    /// resolve which profile to use: the requested one, else the active profile
    /// from the config, else 'default'. falls back to 'default' if the resolved
    /// profile does not exist. returns the resolved name and its files.
    fn resolve_profile(&self, requested: Option<&str>) -> Result<(String, Vec<String>), String> {
        let name = requested
            .map(|s| s.to_owned())
            .or_else(|| self.active_profile.clone())
            .unwrap_or_else(|| "default".to_owned());

        if let Some(files) = self.profiles.get(&name) {
            return Ok((name, files.clone()));
        }

        if name != "default" {
            info!("profile {} not found! trying 'default' profile", name);
            if let Some(files) = self.profiles.get("default") {
                return Ok(("default".to_owned(), files.clone()));
            }
        }

        Err("no 'default' profile found!".to_owned())
    }
}

#[derive(Parser)]
#[command(
    version,
    about = "a dotfile synchronization tool",
    long_about = "tool to manage and synchronize dotfiles across systems. \
                  Supports multiple profiles, git repositories, and backup/restore functionality."
)]
struct Args {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// initialize dotsync: clone the dotfiles repository and create symlinks
    ///
    /// reads ~/.config/dotsync.json, clones (or downloads) the repository to the
    /// configured path, backs up existing files to a timestamped zip, and creates
    /// symlinks for the active profile. if --profile is not given, the active
    /// profile from the config is used (falling back to 'default').
    ///
    /// example: dotsync init --profile=default
    Init {
        #[arg(short, long)]
        profile: Option<String>,
    },

    /// show the current active profile and synced dotfiles
    ///
    /// displays the active profile and lists all symlinked files.
    /// files marked with '+' are properly symlinked, '-' indicates issues.
    ///
    /// example: dotsync status
    Status {},

    /// re-sync symlinks from the config file
    ///
    /// re-reads ~/.config/dotsync.json and creates symlinks for files in the
    /// active profile, removing symlinks for files no longer in it. run this
    /// after editing the config to apply changes.
    ///
    /// example: dotsync refresh
    Refresh {},

    /// create a backup of the current dotfiles
    ///
    /// creates a timestamped zip file of all dotfiles in the active profile.
    /// backup is saved to the configured backup_path. existing files are left
    /// in place (this does not remove them).
    ///
    /// example: dotsync backup
    Backup {},

    /// remove all symlinks for the active profile
    ///
    /// removes all symlinks created by dotsync for the active profile.
    /// this does not delete your actual dotfiles, only the symlinks.
    ///
    /// example: dotsync destroy
    Destroy {},
}

fn expand_home(path: &str) -> PathBuf {
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
    if let Some(rest) = path.strip_prefix("~") {
        PathBuf::from(format!("{}{}", home, rest))
    } else if path.starts_with('/') {
        PathBuf::from(path)
    } else {
        PathBuf::from(home).join(path)
    }
}

fn git_is_installed() -> bool {
    Command::new("git")
        .arg("--version")
        .output()
        .map(|output| output.status.success())
        .unwrap_or(false)
}

fn clone_repository(url: &str, branch: &str, path: &PathBuf) -> Result<(), String> {
    if path.join(".git").exists() {
        info!("repository already exists at {:?}, skipping clone", path);
        return Ok(());
    }

    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)
            .map_err(|e| format!("failed to create directories: {}", e))?;
    }

    let mut cmd = Command::new("git");
    cmd.arg("clone");

    if !branch.is_empty() {
        cmd.arg("--branch").arg(branch);
    }

    cmd.arg(url).arg(path);

    let output = cmd
        .output()
        .map_err(|e| format!("failed to execute git: {}", e))?;

    if output.status.success() {
        info!("successfully cloned repository to {:?}", path);
        Ok(())
    } else {
        Err(format!(
            "git clone failed: {}",
            String::from_utf8_lossy(&output.stderr)
        ))
    }
}

fn download_and_extract_zip(url: &str, path: &PathBuf) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)
            .map_err(|e| format!("failed to create directories: {}", e))?;
    }

    let temp_zip = path.with_extension("zip.tmp");

    let output = Command::new("curl")
        .arg("-L")
        .arg("-o")
        .arg(&temp_zip)
        .arg(url)
        .output()
        .map_err(|e| format!("failed to execute curl: {}", e))?;

    if !output.status.success() {
        return Err(format!(
            "curl failed: {}",
            String::from_utf8_lossy(&output.stderr)
        ));
    }

    info!("downloaded zip file from {}", url);

    let output = Command::new("unzip")
        .arg("-q")
        .arg(&temp_zip)
        .arg("-d")
        .arg(path)
        .output()
        .map_err(|e| format!("failed to execute unzip: {}", e))?;

    if !output.status.success() {
        let _ = std::fs::remove_file(&temp_zip);
        return Err(format!(
            "unzip failed: {}",
            String::from_utf8_lossy(&output.stderr)
        ));
    }

    std::fs::remove_file(&temp_zip)
        .map_err(|e| format!("failed to remove temporary zip file: {}", e))?;

    info!("successfully extracted zip to {:?}", path);
    Ok(())
}

fn init(profile: Option<String>) -> Result<(), String> {
    let mut config = Config::read().map_err(|e| e.to_string())?;

    let (profile_name, profile_files) = config.resolve_profile(profile.as_deref())?;
    info!("profile set to {}", profile_name);

    let source_type = detect_source_type(&config.url);
    info!("detected source type: {}", source_type);

    let repo_path = expand_home(&config.path);

    match source_type {
        SourceType::Zip => {
            info!("downloading zip from {}", config.url);
            download_and_extract_zip(&config.url, &repo_path)?;
        }
        SourceType::GitHttps | SourceType::GitSsh => {
            if !git_is_installed() {
                return Err("git is not installed. please install git to proceed.".to_string());
            }
            let branch = config.branch.as_deref().unwrap_or("");
            info!("cloning repository from {} to {:?}", config.url, repo_path);
            clone_repository(&config.url, branch, &repo_path)?;
        }
    }

    let backup_zip = create_backup(&profile_files, &config.backup_path, true)?;
    info!("backup completed at {:?}", backup_zip);

    create_symlinks(&profile_files, &config.path)?;

    config.active_profile = Some(profile_name.clone());
    config
        .write()
        .map_err(|e| format!("failed to write config file: {}", e))?;

    info!("dotsync initialized with profile '{}'", profile_name);
    Ok(())
}

// TODO: implement rollback logic - if symlink creation fails midway,
// already-created symlinks should be cleaned up to avoid orphaned state
fn create_symlinks(files: &Vec<String>, source_dir: &str) -> Result<(), String> {
    let source_path = expand_home(source_dir.trim_end_matches('/'));

    for file in files {
        let source = source_path.join(file);
        let target = expand_home(file);

        if let Some(parent) = target.parent()
            && !parent.exists()
        {
            fs::create_dir_all(parent)
                .map_err(|e| format!("failed to create directory {:?}: {}", parent, e))?;
        }

        std::os::unix::fs::symlink(&source, &target).map_err(|e| {
            format!(
                "failed to create symlink {:?} -> {:?}: {}",
                source, target, e
            )
        })?;

        info!("created symlink: {:?} -> {:?}", target, source);
    }
    Ok(())
}

fn create_backup(files: &Vec<String>, target_dir: &str, remove_after: bool) -> Result<PathBuf, String> {
    let backup_path = expand_home(target_dir);

    fs::create_dir_all(&backup_path)
        .map_err(|e| format!("failed to create backup directory {:?}: {}", backup_path, e))?;

    let zip_path = backup_path.join(format!(
        "backup_{}.zip",
        chrono::Local::now().format("%Y%m%d%H%M%S")
    ));

    let mut zip = zip::ZipWriter::new(
        fs::File::create(&zip_path)
            .map_err(|e| format!("failed to create zip file {:?}: {}", zip_path, e))?,
    );
    let options = zip::write::SimpleFileOptions::default();
    let mut paths_to_remove = Vec::new();

    for file in files {
        let source = expand_home(file);

        match fs::symlink_metadata(&source) {
            Ok(_) => {}
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
                debug!("skipping backup for non-existent file: {:?}", source);
                continue;
            }
            Err(e) => return Err(format!("failed to inspect {:?}: {}", source, e)),
        }

        add_path_to_zip(&mut zip, &source, file, options)?;
        info!("backed up to zip: {}", file);
        paths_to_remove.push(source);
    }

    zip.finish()
        .map_err(|e| format!("failed to finalize zip: {}", e))?;

    if remove_after {
        for source in paths_to_remove {
            let metadata = fs::symlink_metadata(&source)
                .map_err(|e| format!("failed to inspect {:?}: {}", source, e))?;
            let remove_result = if metadata.file_type().is_dir() {
                fs::remove_dir_all(&source)
            } else {
                // remove_file also removes symlinks, including symlinks to directories.
                fs::remove_file(&source)
            };
            remove_result.map_err(|e| format!("failed to remove {:?}: {}", source, e))?;
        }
    }

    info!("backup created at {:?}", backup_path);
    Ok(zip_path)
}

fn add_path_to_zip(
    zip: &mut zip::ZipWriter<fs::File>,
    path: &PathBuf,
    archive_name: &str,
    options: zip::write::SimpleFileOptions,
) -> Result<(), String> {
    let metadata =
        fs::symlink_metadata(path).map_err(|e| format!("failed to inspect {:?}: {}", path, e))?;

    if metadata.file_type().is_symlink() {
        let target =
            fs::read_link(path).map_err(|e| format!("failed to read symlink {:?}: {}", path, e))?;
        zip.add_symlink(archive_name, target.to_string_lossy(), options)
            .map_err(|e| format!("failed to add symlink to zip: {}", e))?;
    } else if metadata.is_dir() {
        let directory_name = format!("{}/", archive_name.trim_end_matches('/'));
        zip.add_directory(&directory_name, options)
            .map_err(|e| format!("failed to add directory to zip: {}", e))?;

        let entries = fs::read_dir(path)
            .map_err(|e| format!("failed to read directory {:?}: {}", path, e))?;
        for entry in entries {
            let entry = entry.map_err(|e| format!("failed to read directory entry: {}", e))?;
            let child_path = entry.path();
            let child_name = format!(
                "{}/{}",
                archive_name.trim_end_matches('/'),
                entry.file_name().to_string_lossy()
            );
            add_path_to_zip(zip, &child_path, &child_name, options)?;
        }
    } else {
        let content =
            fs::read(path).map_err(|e| format!("failed to read file {:?}: {}", path, e))?;
        zip.start_file(archive_name, options)
            .map_err(|e| format!("failed to add file to zip: {}", e))?;
        zip.write_all(&content)
            .map_err(|e| format!("failed to write to zip: {}", e))?;
    }

    Ok(())
}

fn status() -> Result<(), String> {
    let config = Config::read().map_err(|e| e.to_string())?;

    match &config.active_profile {
        Some(profile) => {
            println!("active profile: {}", profile);
            println!();

            if let Some(files) = config.profiles.get(profile) {
                println!("synced dotfiles ({}):", files.len());
                for file in files {
                    let status = if expand_home(file).is_symlink() {
                        "+"
                    } else {
                        "-"
                    };
                    println!("  {} {}", status, file);
                }
            } else {
                println!("no files found for profile '{}'", profile);
            }
        }
        None => {
            println!("no active profile set.");
            println!("run 'dotsync init' first.")
        }
    }

    Ok(())
}

fn destroy() -> Result<(), String> {
    let config = Config::read().map_err(|e| e.to_string())?;
    match &config.active_profile {
        Some(profile) => {
            println!("active profile: {}", profile);
            if let Some(files) = config.profiles.get(profile) {
                for file in files {
                    match std::fs::remove_file(expand_home(file)) {
                        Ok(_) => println!("removed {}", file),
                        Err(e) => eprintln!("couldn't remove symlink for file {}: {:?}", file, e),
                    }
                }
            } else {
                println!("no files found for profile '{}'", profile);
            }
        }
        None => {
            println!("no active profile set.");
        }
    }
    Ok(())
}

fn refresh() -> Result<(), String> {
    let config = Config::read().map_err(|e| e.to_string())?;

    let (profile_name, profile_files) = config.resolve_profile(None)?;
    info!("refreshing with profile '{}'", profile_name);

    let source_path = expand_home(&config.path);

    // remove symlinks that are no longer in the config
    for file in &profile_files {
        let target = expand_home(file);
        if target.is_symlink() {
            // check if the symlink target still exists in the source repo
            let source = source_path.join(file);
            if !source.exists() {
                std::fs::remove_file(&target)
                    .map_err(|e| format!("failed to remove stale symlink {:?}: {}", target, e))?;
                info!("removed stale symlink: {:?}", target);
            }
        }
    }

    // create symlinks for files that exist in the source repo
    for file in &profile_files {
        let source = source_path.join(file);
        let target = expand_home(file);

        if !source.exists() {
            eprintln!("warning: {} not found in {}, skipping", file, config.path);
            continue;
        }

        if target.is_symlink() {
            // already symlinked, skip
            continue;
        }

        if target.exists() {
            // backup existing file before replacing with symlink
            info!("backing up existing file: {}", file);
            let backup_path = expand_home(&config.backup_path);
            fs::create_dir_all(&backup_path)
                .map_err(|e| format!("failed to create backup directory: {}", e))?;
            
            let timestamp = chrono::Local::now().format("%Y%m%d%H%M%S");
            let backup_file = backup_path.join(format!("{}.backup.{}", file.trim_start_matches('.'), timestamp));
            
            fs::copy(&target, &backup_file)
                .map_err(|e| format!("failed to backup {}: {}", file, e))?;
            
            fs::remove_file(&target)
                .map_err(|e| format!("failed to remove existing {}: {}", file, e))?;
        }

        if let Some(parent) = target.parent()
            && !parent.exists()
        {
            fs::create_dir_all(parent)
                .map_err(|e| format!("failed to create directory {:?}: {}", parent, e))?;
        }

        std::os::unix::fs::symlink(&source, &target)
            .map_err(|e| format!("failed to create symlink {:?} -> {:?}: {}", source, target, e))?;
        info!("created symlink: {:?} -> {:?}", target, source);
    }

    info!("refresh complete for profile '{}'", profile_name);
    Ok(())
}

fn backup() -> Result<(), String> {
    let config = Config::read().map_err(|e| e.to_string())?;

    let (profile_name, profile_files) = config.resolve_profile(None)?;
    info!("backing up profile '{}'", profile_name);

    let backup_zip = create_backup(&profile_files, &config.backup_path, false)?;
    info!("backup created at {:?}", backup_zip);

    Ok(())
}

fn main() {
    let env = Env::default().filter_or("LOG_LEVEL", "info");
    env_logger::init_from_env(env);
    let cli = Args::parse();

    let result: Result<(), String> = match cli.command {
        Commands::Init { profile } => init(profile),
        Commands::Status {} => status(),
        Commands::Destroy {} => destroy(),
        Commands::Refresh {} => refresh(),
        Commands::Backup {} => backup(),
    };

    if let Err(e) = result {
        eprintln!("error: {}", e);
        std::process::exit(1);
    }
}
