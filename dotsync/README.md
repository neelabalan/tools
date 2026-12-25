# dotsync

A simple dotfile synchronization tool written in Rust. Manages your configuration files across systems using git repositories and profiles.

### Overview

- `dotsync` helps you maintain dotfiles by:
    - Cloning your dotfiles repository
    - Creating symlinks to your config files
    - Backing up existing files before making changes
    - Supporting multiple profiles for different setups

The tool keeps one source of truth: the config file at `~/.config/dotsync.json`. Create your config, run `init`, and you're done. Use `refresh` whenever you change the config to re-sync.


### Quick start

1. Create `~/.config/dotsync.json` with your dotfiles configuration
2. Run `dotsync init` (or `dotsync init --profile <name>` to use a specific profile)
3. Run `dotsync refresh` whenever you edit the config to apply changes

### Configuration file sample

> `~/.config/dotsync.json`

```json
{
    "url": "https://github.com/neelabalan/dotfiles",
    "branch": "master",
    "path": "~/.dotfiles",
    "backup_path": "~/.dotfiles/backup/",
    "profiles": {
        "default": [
            ".bashrc",
            ".bash_profile",
            ".tmux.conf",
            ".haskeline",
            ".ruff.toml",
            ".vimrc",
            ".visidatarc",
            ".ipython",
            ".config/starship.toml",
            ".config/nvim",
            ".config/.ghc",
            ".config/kitty",
            ".config/mpv",
            ".config/ranger"
        ],
        "container": [
            ".bashrc",
            ".bash_profile",
            ".config/starship.toml",
            ".config/nvim",
            ".tmux.conf"
        ]
    }
}
```

After running `dotsync init`, the config is updated with the active profile:

```json
{
    "url": "https://github.com/neelabalan/dotfiles",
    "branch": "master",
    "path": "~/.dotfiles",
    "backup_path": "~/.dotfiles/backup/",
    "active_profile": "default",
    "profiles": {
        "default": ["..."],
        "container": ["..."]
    }
}
```

### Workflow

Initialize your dotfiles:

```bash
dotsync init
```

This will:
- Clone your dotfiles repository to the configured path
- Back up existing files to a timestamped zip in `backup_path`
- Create symlinks from your dotfiles repo to your home directory
- Record the active profile in the config

Check the current status:

```bash
dotsync status
```

Re-sync after editing the config:

```bash
dotsync refresh
```

This will:
- Re-read `~/.config/dotsync.json`
- Create symlinks for files in the active profile
- Remove symlinks for files no longer in the config

Create a backup without removing files:

```bash
dotsync backup
```

Remove all symlinks:

```bash
dotsync destroy
```

### Error handling

All errors are logged with context. Check log output with:

```bash
LOG_LEVEL=debug dotsync init
```