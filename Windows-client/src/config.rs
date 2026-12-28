use serde::Deserialize;
use std::{env, fs, path::PathBuf};

const CONFIG_FOLDER: &str = "RC-Tray";
const CONFIG_FILE: &str = "config.toml";
const DEFAULT_CONFIG: &str = r#"# Настройки RC-Tray.

# Дистрибутив WSL, в котором лежат скрипты.
distro = "Ubuntu"

# Папка WSL со скриптами rc.sh и rc-info.py.
scripts_dir = "/home/dima/projects/remote-control"

# Секунды между опросами состояния серверов.
poll_interval_secs = 5
"#;

#[derive(Deserialize, Clone)]
pub struct Config {
    pub distro: String,
    pub scripts_dir: String,
    pub poll_interval_secs: u64,
}

fn config_path() -> PathBuf {
    PathBuf::from(env::var("APPDATA").unwrap())
        .join(CONFIG_FOLDER)
        .join(CONFIG_FILE)
}

// Читает настройки; если файла нет, сначала создаёт его со значениями по умолчанию
pub fn load() -> Config {
    let path = config_path();
    if !path.exists() {
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(&path, DEFAULT_CONFIG).unwrap();
    }
    toml::from_str(&fs::read_to_string(path).unwrap()).unwrap()
}
